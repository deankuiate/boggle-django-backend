from django.urls import path

from .views import (
    CreateGameBySizeView, DeleteGameView, DeleteLeaderBoardEntryView, GameDetailView,
    GameLeaderBoardView, GameListView, GameWordsView, JoinGameView, LeaderBoardDetailView,
    LeaderBoardEntryDetailView, LoginView, LogoutView, MeView, RegisterView,
)

urlpatterns = [
    # ---- games
    path("game/<int:size>/", CreateGameBySizeView.as_view(), name="create-game-by-size"),
    path("games/", GameListView.as_view(), name="game-list"),
    path("games/<uuid:id>/", GameDetailView.as_view(), name="game-detail"),
    path("games/<uuid:id>/delete/", DeleteGameView.as_view(), name="game-delete"),
    path("games/<uuid:id>/words/", GameWordsView.as_view(), name="game-words"),
    path("games/<uuid:id>/join/", JoinGameView.as_view(), name="game-join"),

    # ---- leaderboards
    path("games/<uuid:id>/leaderboard/", GameLeaderBoardView.as_view(), name="game-leaderboard"),
    path("leaderboards/<uuid:id>/", LeaderBoardDetailView.as_view(), name="leaderboard-detail"),
    path("leaderboard-entries/<uuid:id>/", LeaderBoardEntryDetailView.as_view(), name="entry-detail"),
    path("leaderboard/<uuid:id>/delete/", DeleteLeaderBoardEntryView.as_view(), name="entry-delete"),

    # ---- users
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/logout/", LogoutView.as_view(), name="logout"),
    path("auth/me/", MeView.as_view(), name="me"),
]
