"""Serializers for Telegram bot updates using Django REST Framework."""

import rest_framework.serializers


class TelegramUpdateSerializer(
    rest_framework.serializers.Serializer
):  # pylint: disable=abstract-method
    """Serializer for Telegram update objects."""

    class MessageSerializer(
        rest_framework.serializers.Serializer
    ):  # pylint: disable=abstract-method
        """Serializer for Telegram message objects."""

        class FromSerializer(
            rest_framework.serializers.Serializer
        ):  # pylint: disable=abstract-method
            """Serializer for Telegram 'from' user objects."""

            first_name = rest_framework.serializers.CharField()
            id = rest_framework.serializers.IntegerField()
            is_bot = rest_framework.serializers.BooleanField()
            is_premium = rest_framework.serializers.BooleanField()
            language_code = rest_framework.serializers.CharField()
            username = rest_framework.serializers.CharField()

        class ChatSerializer(
            rest_framework.serializers.Serializer
        ):  # pylint: disable=abstract-method
            """Serializer for Telegram chat objects."""

            first_name = rest_framework.serializers.CharField()
            id = rest_framework.serializers.IntegerField()
            type = rest_framework.serializers.CharField()
            username = rest_framework.serializers.CharField()

        chat = ChatSerializer()
        date = rest_framework.serializers.IntegerField()
        vars()["from"] = FromSerializer()
        message_id = rest_framework.serializers.IntegerField()
        text = rest_framework.serializers.CharField()

    update_id = rest_framework.serializers.IntegerField()
    message = MessageSerializer()
