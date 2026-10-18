from django.contrib.auth import authenticate, get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import NotAuthenticated, PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Game, LeaderBoard, LeaderBoardEntry, Player
from .randomGen import random_grid
from .serializers import (
    EntrySubmitSerializer,
    GameListSerializer,
    GameSerializer,
    GameWriteSerializer,
    LeaderBoardEntrySerializer,
    LeaderBoardSerializer,
    RegisterSerializer,
    UserSerializer,
)
from .services import (
    MAX_SIZE,
    MIN_SIZE,
    DictionaryNotFound,
    build_game,
    fill_valid_words,
    load_dictionary,
    points_for,
    solve,
)

User = get_user_model()


# --------------------------------------------------------------- helpers

def check_owner(request, game):
    """A game made by a logged-in user can only be changed by that user.
    Games made by nobody (anonymous) can be changed by anyone."""
    if game.created_by is None:
        return
    if not request.user.is_authenticated:
        raise NotAuthenticated("Log in to change this game.")
    if request.user != game.created_by:
        raise PermissionDenied("Only the person who made this game can change it.")


def bad(msg, code=status.HTTP_400_BAD_REQUEST):
    return Response({"detail": msg}, status=code)


def get_or_make_leaderboard(game):
    lb = getattr(game, "leaderboard", None)
    if lb is None:
        lb = LeaderBoard.objects.create(game=game, title=f"Leaderboard for {game.name}")
    return lb


def default_name(size):
    return f"Random{size}Grid:{timezone.now().strftime('%Y-%m-%d %H:%M:%S')}"


# --------------------------------------------------------------- games

class CreateGameBySizeView(APIView):
    """GET /api/game/<size>/  -> makes and returns a brand-new random game."""
    permission_classes = [AllowAny]

    def get(self, request, size):
        if not MIN_SIZE <= size <= MAX_SIZE:
            return bad(f"size must be between {MIN_SIZE} and {MAX_SIZE}.")
        language = request.query_params.get("dictionary", "English")
        creator = request.user if request.user.is_authenticated else None
        try:
            game = build_game(size=size, name=default_name(size), language=language, creator=creator)
        except DictionaryNotFound as e:
            return bad(str(e))
        return Response(GameSerializer(game).data, status=status.HTTP_201_CREATED)


class GameListView(APIView):
    """
    GET  /api/games/  -> all games, newest first
    POST /api/games/  -> create a game  {"name": "...", "size": 4, "dictionary": "English", "grid": [[...]]}
    """
    permission_classes = [AllowAny]

    def get(self, request):
        qs = Game.objects.all().order_by("-date_created")
        return Response(GameListSerializer(qs, many=True).data)

    def post(self, request):
        s = GameWriteSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        grid = d.get("grid")
        size = len(grid) if grid else d.get("size", 4)
        language = d.get("dictionary", "English")
        creator = request.user if request.user.is_authenticated else None
        try:
            game = build_game(
                size=size, name=d.get("name") or default_name(size),
                language=language, grid=grid, creator=creator,
            )
        except DictionaryNotFound as e:
            return bad(str(e))
        return Response(GameSerializer(game).data, status=status.HTTP_201_CREATED)


class GameDetailView(APIView):
    """
    GET    /api/games/<id>/  -> read one game
    PUT    /api/games/<id>/  -> update (name, and/or new size, and/or new grid)
    PATCH  /api/games/<id>/  -> same as PUT
    DELETE /api/games/<id>/  -> delete the game (and its leaderboard)
    """
    permission_classes = [AllowAny]

    def get(self, request, id):
        return Response(GameSerializer(get_object_or_404(Game, id=id)).data)

    def put(self, request, id):
        game = get_object_or_404(Game, id=id)
        check_owner(request, game)

        s = GameWriteSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        if not any(k in d for k in ("name", "size", "grid", "dictionary")):
            return bad("Send at least one of: name, size, grid, dictionary.")

        language = d.get("dictionary", game.dictionary_language)
        new_grid = d.get("grid")
        if new_grid is None and "size" in d:
            new_grid = random_grid(d["size"])           # new size -> new random board

        try:
            with transaction.atomic():
                if "name" in d:
                    game.name = d["name"]
                if new_grid is not None or language != game.dictionary_language:
                    board = new_grid if new_grid is not None else game.grid
                    solution = solve(board, load_dictionary(language))
                    game.grid, game.size = board, len(board)
                    game.dictionary_language = language
                    game.solution_words = solution
                    fill_valid_words(game, solution)
                    # old scores belong to the old board, so start the leaderboard fresh
                    get_or_make_leaderboard(game).entries.all().delete()
                game.save()
        except DictionaryNotFound as e:
            return bad(str(e))
        return Response(GameSerializer(game).data)

    patch = put

    def delete(self, request, id):
        game = get_object_or_404(Game, id=id)
        check_owner(request, game)
        game.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class DeleteGameView(APIView):
    """DELETE /api/games/<id>/delete/  (the route from the course notes)."""
    permission_classes = [AllowAny]

    def delete(self, request, id):
        game = get_object_or_404(Game, id=id)
        check_owner(request, game)
        game.delete()
        return Response({"message": "game deleted"})


class GameWordsView(APIView):
    """GET /api/games/<id>/words/  -> every valid word with its points."""
    permission_classes = [AllowAny]

    def get(self, request, id):
        game = get_object_or_404(Game, id=id)
        return Response([{"word": w.word, "points": w.points} for w in game.valid_words.order_by("word")])


class JoinGameView(APIView):
    """POST /api/games/<id>/join/  -> a logged-in user joins a game."""
    permission_classes = [IsAuthenticated]

    def post(self, request, id):
        game = get_object_or_404(Game, id=id)
        Player.objects.get_or_create(game=game, user=request.user)
        return Response({"message": "joined game"})


# --------------------------------------------------------------- leaderboards

class GameLeaderBoardView(APIView):
    """
    GET  /api/games/<id>/leaderboard/  -> the leaderboard of a game
    POST /api/games/<id>/leaderboard/  -> save a score
         {"player_name": "Sam", "words": ["cat","cats"], "total_time_seconds": 90}
         (or send "words_found_count" instead of "words")
    """
    permission_classes = [AllowAny]

    def get(self, request, id):
        game = get_object_or_404(Game, id=id)
        return Response(LeaderBoardSerializer(get_or_make_leaderboard(game)).data)

    def post(self, request, id):
        game = get_object_or_404(Game, id=id)
        lb = get_or_make_leaderboard(game)

        s = EntrySubmitSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data

        user = request.user if request.user.is_authenticated else None
        name = (d.get("player_name") or "").strip() or (user.username if user else "Anonymous")

        rejected = []
        if "words" in d:
            valid = set(game.solution_words)
            cleaned = [w.strip().upper() for w in d["words"] if w.strip()]
            accepted = sorted({w for w in cleaned if w in valid})
            rejected = sorted({w for w in cleaned if w not in valid})
            count, score = len(accepted), sum(points_for(w) for w in accepted)
        else:
            accepted = []
            count = d.get("words_found_count", 0)
            score = count

        entry = LeaderBoardEntry.objects.create(
            leaderboard=lb, user=user, player_name=name, words_found_count=count,
            words_found=accepted, total_time_seconds=d.get("total_time_seconds", 0), score=score,
        )
        if user:
            Player.objects.filter(game=game, user=user).update(score=score, completed=True)

        data = LeaderBoardEntrySerializer(entry).data
        data["rejected_words"] = rejected
        return Response(data, status=status.HTTP_201_CREATED)


class LeaderBoardDetailView(APIView):
    """GET /api/leaderboards/<id>/  -> a leaderboard by ITS OWN id."""
    permission_classes = [AllowAny]

    def get(self, request, id):
        return Response(LeaderBoardSerializer(get_object_or_404(LeaderBoard, id=id)).data)


class LeaderBoardEntryDetailView(APIView):
    """
    GET    /api/leaderboard-entries/<id>/  -> one entry
    DELETE /api/leaderboard-entries/<id>/  -> delete one entry
    """
    permission_classes = [AllowAny]

    def get(self, request, id):
        return Response(LeaderBoardEntrySerializer(get_object_or_404(LeaderBoardEntry, id=id)).data)

    def delete(self, request, id):
        entry = get_object_or_404(LeaderBoardEntry, id=id)
        # Entries from logged-in users: only that user or the game's owner may delete them.
        owners = {u for u in (entry.user, entry.leaderboard.game.created_by) if u is not None}
        if entry.user is not None:
            if not request.user.is_authenticated:
                raise NotAuthenticated("Log in to delete this entry.")
            if request.user not in owners:
                raise PermissionDenied("You may not delete this entry.")
        entry.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class DeleteLeaderBoardEntryView(LeaderBoardEntryDetailView):
    """DELETE /api/leaderboard/<id>/delete/  (the route from the course notes)."""
    http_method_names = ["delete", "options"]


# --------------------------------------------------------------- users (stretch goal)

class RegisterView(APIView):
    """POST /api/auth/register/  {"username": "sam", "password": "secret123"}  -> token"""
    permission_classes = [AllowAny]

    def post(self, request):
        s = RegisterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = User.objects.create_user(
            username=s.validated_data["username"],
            password=s.validated_data["password"],
            email=s.validated_data.get("email", ""),
        )
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "user": UserSerializer(user).data}, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    """POST /api/auth/login/  {"username": "sam", "password": "secret123"}  -> token"""
    permission_classes = [AllowAny]

    def post(self, request):
        user = authenticate(username=request.data.get("username"), password=request.data.get("password"))
        if user is None:
            return bad("Wrong username or password.", status.HTTP_401_UNAUTHORIZED)
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "user": UserSerializer(user).data})


class LogoutView(APIView):
    """POST /api/auth/logout/  (send header  Authorization: Token <your token>)"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """GET /api/auth/me/  -> who am I?"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)
