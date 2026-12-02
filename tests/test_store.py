import pytest

from app.config import Settings
from app.seed import seed_catalog
from app.store import InMemoryStore, InvalidQuantity


def test_extended_seed_catalog_is_deterministic_and_idempotent() -> None:
    store = InMemoryStore()
    settings = Settings(seed_products=11, seed_stock=42)

    assert seed_catalog(store, settings) == 11
    assert seed_catalog(store, settings) == 0
    assert store.count_products() == 11
    last_product = store.get_product(11)
    assert last_product is not None
    assert last_product.title == "Wireless Mouse #2"
    assert last_product.stock == 42


def test_store_rejects_nonpositive_quantity_before_reserving_stock() -> None:
    store = InMemoryStore()
    product = store.add_product("One item", 500, "test", 10)

    with pytest.raises(InvalidQuantity):
        store.create_order([(product.id, 0)])

    assert store.get_product(product.id) == product
    assert store.count_orders() == 0
