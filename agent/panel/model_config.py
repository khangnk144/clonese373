"""Per-role model selection: PANEL_EXAMINER_A_MODEL / PANEL_EXAMINER_B_MODEL /
PANEL_MODERATOR_MODEL override MODEL_NAME; everything else comes from the normal settings."""

import dataclasses
import os

ROLE_ENV = {"A": "PANEL_EXAMINER_A_MODEL", "B": "PANEL_EXAMINER_B_MODEL",
            "moderator": "PANEL_MODERATOR_MODEL"}


def model_name_for(role: str, base_name: str) -> str:
    return os.getenv(ROLE_ENV[role], "").strip() or base_name


def default_model_factories(settings=None) -> dict:
    """{"A": factory, "B": factory, "moderator": factory}. Raises ValueError when the model
    configuration (OPENAI_API_KEY...) is missing. Heavy imports stay inside the function."""
    from agent.config import Settings
    from agent.provider import UITModel
    from agent.writing.model_settings import writing_settings
    from agent.writing.token_budget import BudgetedModel

    base = writing_settings(settings or Settings.load())

    def factory(role):
        role_settings = dataclasses.replace(base, model=model_name_for(role, base.model))
        return lambda: BudgetedModel(UITModel(role_settings))

    return {role: factory(role) for role in ROLE_ENV}
