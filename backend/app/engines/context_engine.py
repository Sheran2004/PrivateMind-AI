import re
import math


SYSTEM_RESERVE = 256
MESSAGE_OVERHEAD = 12


class ContextBudgetError(ValueError):
    pass


def estimate_tokens(text: str) -> int:

    if not text:
        return 0

    byte_estimate = math.ceil(
        len(text.encode("utf-8")) / 3
    )

    lexical_estimate = len(
        re.findall(r"\w+|[^\w\s]", text)
    )

    return max(
        byte_estimate,
        lexical_estimate
    )


def message_cost(message: dict) -> int:

    return (
        estimate_tokens(message["content"])
        + MESSAGE_OVERHEAD
    )


def prepare_context(
    messages: list,
    num_ctx: int = 2048,
    num_predict: int = 256
):

    if not messages:
        raise ValueError("Messages cannot be empty.")

    if messages[-1]["role"] != "user":
        raise ValueError(
            "The latest message must be a user message."
        )

    input_budget = (
        num_ctx
        - num_predict
        - SYSTEM_RESERVE
    )

    current_message = messages[-1]

    current_cost = message_cost(
        current_message
    )

    if (
        input_budget <= 0
        or current_cost > input_budget
    ):
        raise ContextBudgetError(
            "The current message exceeds the estimated "
            "context budget. Please shorten your message."
        )

    selected = [current_message]

    used_tokens = current_cost

    history = messages[:-1]

    cursor = len(history)

    while cursor >= 2:

        pair = history[cursor - 2:cursor]

        if (
            pair[0]["role"] != "user"
            or pair[1]["role"] != "assistant"
        ):
            break

        pair_cost = sum(
            message_cost(message)
            for message in pair
        )

        if used_tokens + pair_cost > input_budget:
            break

        selected = pair + selected

        used_tokens += pair_cost

        cursor -= 2

    selected_history = len(selected) - 1

    return selected, {
        "context_window": num_ctx,
        "output_token_reserve": num_predict,
        "system_token_reserve": SYSTEM_RESERVE,
        "input_token_budget": input_budget,
        "estimated_input_tokens": used_tokens,
        "available_history_messages": len(history),
        "included_history_messages": selected_history,
        "excluded_history_messages": (
            len(history) - selected_history
        ),
        "context_trimmed": (
            selected_history < len(history)
        )
    }