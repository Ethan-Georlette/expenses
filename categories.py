from enum import Enum


class Category(str, Enum):
    HOUSING = "housing"
    GROCERIES = "groceries"
    RESTAURANTS = "restaurants"
    TRANSPORT = "transport"
    BILLS = "bills"
    SHOPPING = "shopping"
    HEALTH = "health"
    ENTERTAINMENT = "entertainment"
    SUBSCRIPTIONS = "subscriptions"
    TRAVEL = "travel"
    OTHER = "other"
    UNCATEGORIZED = "uncategorized"