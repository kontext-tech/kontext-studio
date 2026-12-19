from pydantic import Field, RootModel

from kontext.jobs.base import BaseJobParams
from kontext.jobs.decorators import params_model_to_job_params


class _EngineChoice(RootModel[str]):
    pass


class _Params(BaseJobParams):
    engine: _EngineChoice = Field(default=_EngineChoice("DuckDB"))


def test_root_model_default_is_unwrapped_for_job_metadata():
    parameters = params_model_to_job_params(_Params)

    assert len(parameters) == 1
    assert parameters[0].default_value == "DuckDB"
