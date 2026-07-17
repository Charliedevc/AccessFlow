from dataclasses import dataclass

from fastapi import Header


@dataclass(frozen=True)
class Actor:
    identity: str
    role: str


def get_actor(
    x_actor: str = Header(default="demo.admin@accessflow.dev"),
    x_actor_role: str = Header(default="admin"),
) -> Actor:
    return Actor(identity=x_actor, role=x_actor_role.lower())
