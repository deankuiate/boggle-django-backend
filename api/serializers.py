from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Game, LeaderBoard, LeaderBoardEntry
from .services import MAX_SIZE, MIN_SIZE, is_valid_grid

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email")
        read_only_fields = fields


class LeaderBoardEntrySerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = LeaderBoardEntry
        fields = (
            "id", "leaderboard", "user", "player_name", "words_found_count",
            "words_found", "total_time_seconds", "score", "saved_at",
        )
        read_only_fields = fields


class LeaderBoardSerializer(serializers.ModelSerializer):
    entries = LeaderBoardEntrySerializer(many=True, read_only=True)

    class Meta:
        model = LeaderBoard
        fields = ("id", "game", "title", "entries")
        read_only_fields = fields


class GameSerializer(serializers.ModelSerializer):
    leaderboard = LeaderBoardSerializer(read_only=True)
    created_by = serializers.SlugRelatedField(slug_field="username", read_only=True)
    word_count = serializers.SerializerMethodField()

    class Meta:
        model = Game
        fields = (
            "id", "name", "size", "grid", "dictionary_language", "solution_words",
            "word_count", "created_by", "date_created", "leaderboard",
        )
        read_only_fields = fields

    def get_word_count(self, obj):
        return len(obj.solution_words)


class GameListSerializer(GameSerializer):
    """Same as GameSerializer but without the (long) solution list."""

    class Meta(GameSerializer.Meta):
        fields = tuple(f for f in GameSerializer.Meta.fields if f != "solution_words")
        read_only_fields = fields


class GameWriteSerializer(serializers.Serializer):
    """What a client may send to create (POST) or update (PUT/PATCH) a game."""
    name = serializers.CharField(max_length=200, required=False)
    size = serializers.IntegerField(min_value=MIN_SIZE, max_value=MAX_SIZE, required=False)
    grid = serializers.ListField(required=False)
    dictionary = serializers.CharField(max_length=25, required=False)

    def validate_grid(self, value):
        if not is_valid_grid(value):
            raise serializers.ValidationError(
                f"grid must be a square list of 1-2 letter tiles, size {MIN_SIZE}-{MAX_SIZE}."
            )
        return value


class EntrySubmitSerializer(serializers.Serializer):
    """What a client sends to save a score on the leaderboard."""
    player_name = serializers.CharField(max_length=100, required=False, allow_blank=True)
    words = serializers.ListField(child=serializers.CharField(), required=False)
    words_found_count = serializers.IntegerField(min_value=0, required=False)
    total_time_seconds = serializers.IntegerField(min_value=0, required=False, default=0)


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(min_length=6, write_only=True)
    email = serializers.EmailField(required=False, allow_blank=True)

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("That username is already taken.")
        return value
