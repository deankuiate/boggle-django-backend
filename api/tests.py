import uuid

from rest_framework.test import APIClient, APITestCase

from .models import Game, LeaderBoard, LeaderBoardEntry, ValidWord
from .randomGen import random_grid
from .services import load_dictionary

# "cat" and "cats" can be traced on this board ("act" can not)
GRID = [["C", "A", "T"],
        ["X", "X", "S"],
        ["X", "X", "X"]]


class Base(APITestCase):
    def make_game(self, client=None, **extra):
        body = {"name": "test", "grid": GRID, **extra}
        r = (client or self.client).post("/api/games/", body, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def login(self, name="alice", pw="secret123"):
        r = self.client.post("/api/auth/register/", {"username": name, "password": pw}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION="Token " + r.json()["token"])
        return c


class HelperTests(Base):
    def test_random_grid_shapes(self):
        for n in range(3, 11):
            g = random_grid(n)
            self.assertEqual(len(g), n)
            self.assertTrue(all(len(row) == n for row in g))

    def test_dictionary_loads(self):
        self.assertIn("cat", load_dictionary("English"))


class GameCrudTests(Base):
    def test_create_random_game_by_size_with_leaderboard(self):
        r = self.client.get("/api/game/4/")
        self.assertEqual(r.status_code, 201)
        d = r.json()
        self.assertEqual(d["size"], 4)
        self.assertEqual(len(d["grid"]), 4)
        self.assertEqual(d["leaderboard"]["entries"], [])
        self.assertTrue(LeaderBoard.objects.filter(game_id=d["id"]).exists())

    def test_size_limits(self):
        self.assertEqual(self.client.get("/api/game/2/").status_code, 400)
        self.assertEqual(self.client.get("/api/game/11/").status_code, 400)
        self.assertEqual(self.client.get("/api/game/10/").status_code, 201)

    def test_post_creates_game(self):
        d = self.make_game()
        self.assertIn("CAT", d["solution_words"])
        self.assertIn("CATS", d["solution_words"])
        self.assertNotIn("ACT", d["solution_words"])
        self.assertEqual(ValidWord.objects.filter(game_id=d["id"]).count(), d["word_count"])

    def test_post_validation(self):
        for bad in ({"size": 2}, {"size": 99}, {"grid": [["A"]]}, {"grid": [["A", "B"], ["C"]]},
                    {"grid": [["1", "A", "B"]] * 3}):
            self.assertEqual(self.client.post("/api/games/", bad, format="json").status_code, 400, bad)

    def test_post_random_by_size(self):
        d = self.client.post("/api/games/", {"size": 5, "name": "five"}, format="json").json()
        self.assertEqual((d["size"], d["name"]), (5, "five"))

    def test_list_and_detail(self):
        a, b = self.make_game()["id"], self.make_game()["id"]
        ids = {g["id"] for g in self.client.get("/api/games/").json()}
        self.assertEqual(ids, {a, b})
        self.assertNotIn("solution_words", self.client.get("/api/games/").json()[0])
        self.assertEqual(self.client.get(f"/api/games/{a}/").json()["id"], a)
        self.assertEqual(self.client.get(f"/api/games/{uuid.uuid4()}/").status_code, 404)

    def test_update_name(self):
        gid = self.make_game()["id"]
        r = self.client.put(f"/api/games/{gid}/", {"name": "renamed"}, format="json")
        self.assertEqual((r.status_code, r.json()["name"]), (200, "renamed"))
        self.assertEqual(Game.objects.get(id=gid).name, "renamed")

    def test_update_grid_resolves_and_clears_leaderboard(self):
        gid = self.make_game()["id"]
        self.client.post(f"/api/games/{gid}/leaderboard/", {"words": ["cat"]}, format="json")
        new_grid = [["X", "X", "X"], ["X", "C", "X"], ["X", "X", "X"]]
        r = self.client.patch(f"/api/games/{gid}/", {"grid": new_grid}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["solution_words"], [])
        self.assertEqual(self.client.get(f"/api/games/{gid}/leaderboard/").json()["entries"], [])
        self.assertEqual(ValidWord.objects.filter(game_id=gid).count(), 0)

    def test_update_size_makes_new_board(self):
        gid = self.make_game()["id"]
        r = self.client.put(f"/api/games/{gid}/", {"size": 5}, format="json")
        self.assertEqual((r.json()["size"], len(r.json()["grid"])), (5, 5))

    def test_update_needs_something(self):
        gid = self.make_game()["id"]
        self.assertEqual(self.client.put(f"/api/games/{gid}/", {}, format="json").status_code, 400)
        self.assertEqual(self.client.put(f"/api/games/{uuid.uuid4()}/", {"name": "x"}, format="json").status_code, 404)

    def test_delete_game_removes_everything(self):
        g = self.make_game()
        e = self.client.post(f"/api/games/{g['id']}/leaderboard/", {"words": ["cat"]}, format="json").json()
        self.assertEqual(self.client.delete(f"/api/games/{g['id']}/").status_code, 204)
        self.assertEqual(self.client.get(f"/api/games/{g['id']}/").status_code, 404)
        self.assertFalse(LeaderBoardEntry.objects.filter(id=e["id"]).exists())
        self.assertEqual(self.client.delete(f"/api/games/{g['id']}/").status_code, 404)

    def test_course_delete_route(self):
        gid = self.make_game()["id"]
        self.assertEqual(self.client.delete(f"/api/games/{gid}/delete/").status_code, 200)
        self.assertFalse(Game.objects.filter(id=gid).exists())

    def test_unknown_language(self):
        r = self.client.post("/api/games/", {"size": 3, "dictionary": "Klingon"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.client.get("/api/game/3/?dictionary=Klingon").status_code, 400)

    def test_words_endpoint(self):
        gid = self.make_game()["id"]
        words = {w["word"]: w["points"] for w in self.client.get(f"/api/games/{gid}/words/").json()}
        self.assertEqual(words["CAT"], 1)


class LeaderBoardTests(Base):
    def test_submit_words_scores_and_sorts(self):
        g = self.make_game()
        gid = g["id"]
        low = self.client.post(f"/api/games/{gid}/leaderboard/",
                               {"player_name": "low", "words": ["cat"], "total_time_seconds": 5}, format="json")
        high = self.client.post(f"/api/games/{gid}/leaderboard/",
                                {"player_name": "high", "words": ["Cat", "CATS", "cat", "dog"]}, format="json")
        self.assertEqual(low.status_code, 201)
        self.assertEqual(low.json()["score"], 1)
        h = high.json()
        self.assertEqual((h["score"], h["words_found_count"]), (2, 2))
        self.assertEqual(h["rejected_words"], ["DOG"])
        board = self.client.get(f"/api/games/{gid}/leaderboard/").json()
        self.assertEqual([e["player_name"] for e in board["entries"]], ["high", "low"])

    def test_submit_by_count_and_defaults(self):
        gid = self.make_game()["id"]
        r = self.client.post(f"/api/games/{gid}/leaderboard/", {"words_found_count": 7}, format="json").json()
        self.assertEqual((r["score"], r["player_name"]), (7, "Anonymous"))

    def test_submit_validation(self):
        gid = self.make_game()["id"]
        self.assertEqual(self.client.post(f"/api/games/{gid}/leaderboard/", {"words": "cat"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(f"/api/games/{gid}/leaderboard/", {"total_time_seconds": -1}, format="json").status_code, 400)
        self.assertEqual(self.client.post(f"/api/games/{uuid.uuid4()}/leaderboard/", {}, format="json").status_code, 404)

    def test_leaderboard_by_its_own_id(self):
        g = self.make_game()
        r = self.client.get(f"/api/leaderboards/{g['leaderboard']['id']}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["game"], g["id"])

    def test_get_and_delete_entry(self):
        gid = self.make_game()["id"]
        e = self.client.post(f"/api/games/{gid}/leaderboard/", {"words": ["cat"]}, format="json").json()
        self.assertEqual(self.client.get(f"/api/leaderboard-entries/{e['id']}/").json()["id"], e["id"])
        self.assertEqual(self.client.delete(f"/api/leaderboard-entries/{e['id']}/").status_code, 204)
        self.assertEqual(self.client.get(f"/api/leaderboard-entries/{e['id']}/").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/leaderboard-entries/{e['id']}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/games/{gid}/leaderboard/").json()["entries"], [])

    def test_course_delete_entry_route(self):
        gid = self.make_game()["id"]
        e = self.client.post(f"/api/games/{gid}/leaderboard/", {}, format="json").json()
        self.assertEqual(self.client.delete(f"/api/leaderboard/{e['id']}/delete/").status_code, 204)
        self.assertFalse(LeaderBoardEntry.objects.filter(id=e["id"]).exists())


class AuthTests(Base):
    def test_register_login_me_logout(self):
        c = self.login("sam")
        self.assertEqual(c.get("/api/auth/me/").json()["username"], "sam")
        r = self.client.post("/api/auth/login/", {"username": "sam", "password": "secret123"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("token", r.json())
        self.assertEqual(c.post("/api/auth/logout/").status_code, 204)
        self.assertEqual(c.get("/api/auth/me/").status_code, 401)

    def test_register_and_login_errors(self):
        self.login("sam")
        dup = self.client.post("/api/auth/register/", {"username": "SAM", "password": "secret123"}, format="json")
        short = self.client.post("/api/auth/register/", {"username": "x", "password": "123"}, format="json")
        wrong = self.client.post("/api/auth/login/", {"username": "sam", "password": "nope"}, format="json")
        self.assertEqual((dup.status_code, short.status_code, wrong.status_code), (400, 400, 401))
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_owner_rules(self):
        alice, bob = self.login("alice"), self.login("bob")
        g = self.make_game(client=alice)
        self.assertEqual(g["created_by"], "alice")
        url = f"/api/games/{g['id']}/"
        self.assertEqual(self.client.put(url, {"name": "x"}, format="json").status_code, 401)
        self.assertEqual(bob.put(url, {"name": "x"}, format="json").status_code, 403)
        self.assertEqual(bob.delete(url).status_code, 403)
        self.assertEqual(alice.put(url, {"name": "mine"}, format="json").status_code, 200)
        self.assertEqual(alice.delete(url).status_code, 204)

    def test_logged_in_score_uses_username_and_entry_rules(self):
        alice, bob = self.login("alice"), self.login("bob")
        g = self.make_game(client=alice)
        e = bob.post(f"/api/games/{g['id']}/leaderboard/", {"words": ["cat"]}, format="json").json()
        self.assertEqual(e["player_name"], "bob")
        self.assertEqual(e["user"]["username"], "bob")
        url = f"/api/leaderboard-entries/{e['id']}/"
        carol = self.login("carol")
        self.assertEqual(self.client.delete(url).status_code, 401)
        self.assertEqual(carol.delete(url).status_code, 403)
        self.assertEqual(alice.delete(url).status_code, 204)       # the game's owner may

    def test_join_game(self):
        g = self.make_game()
        self.assertEqual(self.client.post(f"/api/games/{g['id']}/join/").status_code, 401)
        self.assertEqual(self.login("kid").post(f"/api/games/{g['id']}/join/").status_code, 200)
