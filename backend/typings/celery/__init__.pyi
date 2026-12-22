from collections.abc import Callable
from typing import Any, ParamSpec, Protocol, TypeVar

P = ParamSpec("P")
R = TypeVar("R")


class CeleryTask(Protocol[P, R]):
    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R: ...
    def delay(self, *args: P.args, **kwargs: P.kwargs) -> Any: ...
    def apply_async(
        self,
        args: tuple[Any, ...] | None = None,
        kwargs: dict[str, Any] | None = None,
        queue: str | None = None,
        countdown: float | None = None,
    ) -> Any: ...


class CeleryConf:
    def update(self, **kwargs: Any) -> None: ...


class Celery:
    conf: CeleryConf

    def __init__(
        self,
        main: str | None = None,
        broker: str | None = None,
        backend: str | None = None,
        include: list[str] | None = None,
    ) -> None: ...

    def task(
        self,
        *,
        name: str | None = None,
        queue: str | None = None,
        bind: bool = False,
        max_retries: int | None = None,
        default_retry_delay: int | None = None,
    ) -> Callable[[Callable[P, R]], CeleryTask[P, R]]: ...
