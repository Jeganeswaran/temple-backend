from ..models import User

EDITABLE_PROFILE_FIELDS = ("full_name", "preferred_language")


def update_profile(*, user: User, **changes) -> User:
    fields = [field for field in EDITABLE_PROFILE_FIELDS if field in changes]
    for field in fields:
        setattr(user, field, changes[field])
    if fields:
        user.save(update_fields=[*fields, "updated_at"])
    return user
