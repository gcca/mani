"""Views for handling Telegram webhooks."""

import functools
import json
import logging
import threading
import typing

import django.core.cache
import django.urls
import httpx
import pydantic
import rest_framework.request
import rest_framework.response
import rest_framework.views
import xai_sdk
import xai_sdk.chat

import mani_expenses.models

from . import models, serializers


class TelegramWebhookAPIView(rest_framework.views.APIView):
    """Telegram webhook view for capturing entries."""

    def post(
        self, request: rest_framework.request.Request, *args, **kwargs
    ) -> rest_framework.response.Response:
        """Handle POST requests from Telegram."""
        _ = args, kwargs

        threading.Thread(
            target=self.ProcessUpdate, args=(request.data,), daemon=True
        ).start()

        return rest_framework.response.Response({}, status=200)

    def ProcessUpdate(self, data: typing.Dict[str, typing.Any]) -> None:
        """Process the incoming update data."""

        serializer = serializers.TelegramUpdateSerializer(data=data)

        if serializer.is_valid():
            validated_data = serializer.validated_data
            entry = models.Entry.objects.create(data=validated_data)

            self.ProcessEntry(entry, validated_data)

        else:
            logging.warning("Invalid data received: %s", serializer.errors)

    def ProcessEntry(
        self, entry: models.Entry, data: typing.Dict[str, typing.Any]
    ) -> None:
        """Store expense data from the entry."""

        try:
            _ProcessEntry(data, entry)
        except Exception as error:  # pylint: disable=broad-except
            logging.error("Error processing entry: %s", error)


def _ProcessEntry(
    data: typing.Dict[str, typing.Any], entry: models.Entry
) -> None:
    """Use XAI to analyze and log the provided text."""

    try:
        text = data["message"]["text"].strip()
    except KeyError as error:
        logging.error("Text not found in data: %s", error)
        return

    if not text:
        logging.info("Empty text received, skipping processing.")
        return

    try:
        username = data["message"]["from"]["username"]
    except KeyError as error:
        logging.error("Username not found in data: %s", error)
        return

    telegram_bot_token = _GetTelegramBotToken()
    xai_api_key, xai_model, entry_prompt = _GetXaiValues()

    tool_map = {
        "Mani_FC_ExpenseList": (
            ManiFCEmptyRequest,
            functools.partial(_Mani_FC_ExpenseList, username),
        ),
        "Mani_FC_RegisterExpense": (
            ManiFCRegisterExpenseRequest,
            functools.partial(_Mani_FC_RegisterExpense, username, entry),
        ),
        "Mani_FC_SummaryExpenses": (
            ManiFCEmptyRequest,
            functools.partial(_Mani_FC_SummaryExpenses, username),
        ),
    }

    chat_response_content = _Mani_Process(
        xai_api_key, xai_model, text, entry_prompt, tool_map
    )

    logging.info(
        "Mani result (username=%s): %s",
        username,
        chat_response_content,
    )

    result_text = chat_response_content
    chat_id = data["message"]["chat"]["id"]

    with httpx.Client() as client:
        response = client.post(
            f"https://api.telegram.org/bot{telegram_bot_token}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": result_text,
                "parse_mode": "HTML",
            },
        )
        if response.status_code != 200:
            logging.error("Failed to send summary message: %s", response.text)


def _GetXaiValues() -> typing.Tuple[str, str, str]:
    """Retrieve xAI configuration values from cache or database."""

    cache_key = "mani_hooks_setting_process_xai_values"
    xai_values = django.core.cache.cache.get(cache_key)

    if not xai_values:
        xai_values = (
            models.Setting.objects.filter(name="default")
            .values_list("xai_api_key", "xai_model", "entry_prompt")
            .first()
        )
        if not xai_values:
            logging.error("No xAI settings found.")
            raise ValueError("xAI settings are not configured.")
        django.core.cache.cache.set(cache_key, xai_values, timeout=900)

    return xai_values


def _GetTelegramBotToken() -> str:
    """Retrieve the Telegram bot token from cache or database."""

    cache_key = "mani_hools_setting_telegram_bot_token"
    telegram_bot_token = django.core.cache.cache.get(cache_key)

    if not telegram_bot_token:
        telegram_bot_token = (
            models.Setting.objects.filter(name="default")
            .values_list("telegram_bot_token", flat=True)
            .first()
        )

        if not telegram_bot_token:
            logging.fatal("Telegram bot token not found in settings.")
            raise ValueError("Telegram bot token is not configured.")

        django.core.cache.cache.set(cache_key, telegram_bot_token, timeout=900)

    return telegram_bot_token


def _Mani_Process(
    xai_api_key: str,
    xai_model: str,
    text: str,
    entry_prompt: str,
    tool_map: typing.Dict[
        str,
        typing.Tuple[
            typing.Type[pydantic.BaseModel],
            typing.Callable[[pydantic.BaseModel], str],
        ],
    ],
) -> str:
    """Process the text using xAI with tool integration."""

    tool_definitions = _GetToolDefinitions(tool_map)

    xai_client = xai_sdk.Client(api_key=xai_api_key, timeout=3600)
    xai_chat = xai_client.chat.create(
        model=xai_model, tools=tool_definitions, tool_choice="auto"
    )
    xai_chat.append(xai_sdk.chat.system(entry_prompt))
    xai_chat.append(xai_sdk.chat.user(text))

    response = xai_chat.sample()

    while response.tool_calls:
        for tool_call in response.tool_calls:
            result = _FCCall(tool_call, tool_map)
            xai_chat.append(xai_sdk.chat.tool_result(result))

        response = xai_chat.sample()

    return response.content


def _GetToolDefinitions(
    tool_map: typing.Dict[
        str,
        typing.Tuple[
            typing.Type[pydantic.BaseModel],
            typing.Callable[[pydantic.BaseModel], str],
        ],
    ],
) -> typing.List[xai_sdk.chat.chat_pb2.Tool]:
    """Retrieve tool definitions from cache or database."""

    cache_key = "mani_hooks_fc_definitions"
    fcdefinitions = django.core.cache.cache.get(cache_key)

    if not fcdefinitions:
        fcdefinitions = list(
            models.FCDefinition.objects.values_list("name", "description")
        )
        django.core.cache.cache.set(cache_key, fcdefinitions, timeout=900)

    return [
        xai_sdk.chat.tool(
            name=name,
            description=description,
            parameters=tool_map[name][0].model_json_schema(),
        )
        for name, description in fcdefinitions
    ]


def _FCCall(
    tool_call: xai_sdk.chat.chat_pb2.ToolCall,
    tool_map: typing.Dict[
        str,
        typing.Tuple[
            typing.Type[pydantic.BaseModel],
            typing.Callable[[pydantic.BaseModel], str],
        ],
    ],
) -> str:
    """Invoke the appropriate function based on the tool call."""
    name = tool_call.function.name
    arguments = json.loads(tool_call.function.arguments)

    fc_request, fc_call = tool_map[name]
    request = fc_request.model_validate(arguments)

    return fc_call(request)


class ManiFCEmptyRequest(pydantic.BaseModel):
    """Request model for Mani_FC_ExpenseList tool."""


def _Mani_FC_ExpenseList(username: str, _: ManiFCEmptyRequest) -> str:
    """Fetch the user's expense list."""

    expenses = (
        mani_expenses.models.Expense.objects.filter(owner__name=username)
        .values_list("amount", "description", "emoji", "created_at")
        .order_by("-created_at")
    )

    result = [
        {
            "emoji": emoji,
            "amount": float(amount),
            "date": created_at.strftime("%d/%m/%y"),
            "description": description,
        }
        for amount, description, emoji, created_at in expenses
    ]

    return json.dumps(result)


class ManiFCRegisterExpenseRequest(pydantic.BaseModel):
    """Request model for Mani_FC_RegisterExpense tool."""

    amount: float
    description: str
    emoji: str


def _Mani_FC_RegisterExpense(
    username: str, entry: models.Entry, request: ManiFCRegisterExpenseRequest
) -> str:
    """Register a new expense for the user."""

    owner, _ = mani_expenses.models.Owner.objects.get_or_create(name=username)

    expense = mani_expenses.models.Expense.objects.create(
        amount=request.amount,
        description=request.description,
        emoji=request.emoji,
        owner=owner,
        entry=entry,
    )

    date_s = expense.created_at.strftime("%d/%m/%y")

    logging.info(
        "Registered expense for user %s: %s %s %s %s",
        username,
        request.emoji,
        request.amount,
        date_s,
        request.description,
    )

    return (
        "Expense registered:"
        f" {request.emoji} {request.amount:.2f} {date_s} {request.description}"
    )


def _Mani_FC_SummaryExpenses(username: str, _: ManiFCEmptyRequest) -> str:
    """Provide a summary of the user's expenses."""

    cache_key = "mani_hools_setting_telegram_bot_token"
    telegram_bot_token = django.core.cache.cache.get(cache_key)

    if not telegram_bot_token:
        telegram_bot_token = (
            models.Setting.objects.filter(name="default")
            .values_list("telegram_bot_token", flat=True)
            .first()
        )

        if not telegram_bot_token:
            logging.fatal("Telegram bot token not found in settings.")
            return "Error: Telegram bot token not found."

        django.core.cache.cache.set(cache_key, telegram_bot_token, timeout=900)

    expenses = (
        mani_expenses.models.Expense.objects.filter(owner__name=username)
        .values_list("amount", "description", "emoji", "created_at")
        .order_by("-created_at")
    )

    lines = "".join(
        f"{emoji} {amount:7.2f}  {created_at.strftime('%d/%m/%y')}  {description}\n"
        for amount, description, emoji, created_at in expenses
    )

    if not lines:
        logging.info("No expenses found for user: %s", username)
        lines = "No expenses found.\n"

    return f"<pre>{lines}</pre>"


class TelegramSetupAPIView(rest_framework.views.APIView):
    """View for setting up Telegram bot webhook."""

    def post(
        self, request: rest_framework.request.Request, *args, **kwargs
    ) -> rest_framework.response.Response:
        """Handle POST requests to set up the webhook."""
        _ = args, kwargs

        try:
            self.ValidateAction(request)
        except PermissionError as error:
            return rest_framework.response.Response(
                {"error": str(error)}, status=403
            )

        cache_key = "mani_hools_setting_telegram_bot_token"
        telegram_bot_token = django.core.cache.cache.get(cache_key)

        if not telegram_bot_token:
            telegram_bot_token = (
                models.Setting.objects.filter(name="default")
                .values_list("telegram_bot_token", flat=True)
                .first()
            )

            if not telegram_bot_token:
                logging.fatal("Telegram bot token not found in settings.")
                return rest_framework.response.Response(
                    {"error": "Telegram bot token not found."}, status=500
                )

            django.core.cache.cache.set(
                cache_key, telegram_bot_token, timeout=900
            )

        webhook_url = request.build_absolute_uri(
            django.urls.reverse("mani:mani_hooks:entry")
        )

        with httpx.Client() as client:
            response = client.post(
                f"https://api.telegram.org/bot{telegram_bot_token}/setWebhook",
                json={"url": webhook_url},
            )
            if response.status_code == 200:
                return rest_framework.response.Response(
                    {
                        "status": "Webhook set successfully.",
                        "webhook_url": webhook_url,
                    }
                )

        logging.error("Failed to set webhook: %s", response.text)
        return rest_framework.response.Response(
            {
                "error": "Failed to set webhook.",
                "details": response.text,
                "webhook_url": webhook_url,
            }
        )

    @staticmethod
    def ValidateAction(request: rest_framework.request.Request) -> None:
        """Validate action to the setup endpoint."""

        cache_key = "mani_hools_setting_action_key"
        action_key = django.core.cache.cache.get(cache_key)

        if not action_key:
            action_key = (
                models.Setting.objects.filter(name="default")
                .values_list("action_key", flat=True)
                .first()
            )

            if not action_key:
                logging.fatal("action key not found in settings.")
                raise PermissionError("action key not configured.")

            django.core.cache.cache.set(cache_key, action_key, timeout=900)

        request_key = request.data.get("action_key")

        if action_key != request_key:
            raise PermissionError("Invalid action key provided.")
