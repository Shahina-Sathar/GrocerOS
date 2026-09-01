"""Centralized permission helpers for role-based access control."""

from fastapi import HTTPException, status

from app.models.user import User, UserRole


def ensure_not_cashier(user: User) -> None:
    """Raise 403 if user is a cashier."""
    if user.role == UserRole.CASHIER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")


def ensure_owner(user: User) -> None:
    """Raise 403 if user is not an owner."""
    if user.role != UserRole.OWNER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Owner access required")


def ensure_can_manage_products(user: User) -> None:
    """Cashiers cannot manage products."""
    ensure_not_cashier(user)


def ensure_can_manage_purchases(user: User) -> None:
    """Cashiers cannot manage purchases."""
    ensure_not_cashier(user)


def ensure_can_manage_clearance(user: User) -> None:
    """Cashiers cannot manage clearance."""
    ensure_not_cashier(user)


def ensure_can_view_analytics(user: User) -> None:
    """Cashiers cannot view analytics/revenue."""
    ensure_not_cashier(user)


def ensure_can_manage_users(user: User) -> None:
    """Only owners can manage staff accounts."""
    ensure_owner(user)
