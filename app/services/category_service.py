from typing import Dict, List

from sqlalchemy.orm import Session

from app.core.cache import Cache
from app.core.exceptions import NotFoundError
from app.models.category import Category
from app.models.product import Product, ProductStatus

CACHE_KEY_TREE = "category:tree"
CACHE_TTL_SECONDS = 600


class CategoryService:
    """
    Implements 2.2.5: DFS traversal over the category tree for related-product
    recommendations, with the tree cached in Redis to avoid re-querying MySQL
    on every request (category trees change rarely relative to how often
    they're read).
    """

    def __init__(self, db: Session):
        self.db = db

    # ---------- Tree building / caching ----------

    def _build_tree_from_db(self) -> Dict[int, dict]:
        """Load every category once, build an adjacency map keyed by id."""
        categories = self.db.query(Category).all()
        nodes: Dict[int, dict] = {
            c.id: {"id": c.id, "name": c.name, "parent_id": c.parent_id, "children": []}
            for c in categories
        }
        for node in nodes.values():
            parent_id = node["parent_id"]
            if parent_id is not None and parent_id in nodes:
                nodes[parent_id]["children"].append(node["id"])
        return nodes

    def get_tree_map(self) -> Dict[int, dict]:
        """Returns {category_id: node} adjacency map, using Redis cache."""
        cached = Cache.get(CACHE_KEY_TREE)
        if cached is not None:
            # JSON round-trip turns int keys into strings; normalize back.
            return {int(k): v for k, v in cached.items()}

        nodes = self._build_tree_from_db()
        Cache.set(CACHE_KEY_TREE, nodes, ttl_seconds=CACHE_TTL_SECONDS)
        return nodes

    def invalidate_cache(self) -> None:
        """Call this after any category create/update/delete."""
        Cache.delete(CACHE_KEY_TREE)

    # ---------- DFS traversal ----------

    def dfs_descendant_ids(self, root_id: int) -> List[int]:
        """
        Iterative DFS (explicit stack, avoids recursion-depth issues on deep
        trees) collecting every descendant category id of root_id, root included.
        """
        nodes = self.get_tree_map()
        if root_id not in nodes:
            raise NotFoundError("Category not found")

        visited: List[int] = []
        stack = [root_id]
        seen = set()
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            visited.append(current)
            # Push children in reverse so traversal order matches insertion order
            for child_id in reversed(nodes[current]["children"]):
                if child_id not in seen:
                    stack.append(child_id)
        return visited

    def get_subtree(self, root_id: int) -> dict:
        """Return the nested tree structure (for CategoryTreeNode schema)."""
        nodes = self.get_tree_map()
        if root_id not in nodes:
            raise NotFoundError("Category not found")

        def build(node_id: int) -> dict:
            node = nodes[node_id]
            return {
                "id": node["id"],
                "name": node["name"],
                "children": [build(c) for c in node["children"]],
            }

        return build(root_id)

    # ---------- Recommendations ----------

    def recommend_products(self, category_id: int, exclude_product_id: int = None,
                            limit: int = 10) -> List[Product]:
        """
        Recommend active products from the given category and all its
        descendant categories, found via DFS. This lets e.g. a 'Laptops'
        recommendation also surface products filed under 'Gaming Laptops'
        or 'Ultrabooks' subcategories without a separate query per level.
        """
        category_ids = self.dfs_descendant_ids(category_id)
        query = (
            self.db.query(Product)
            .filter(Product.category_id.in_(category_ids))
            .filter(Product.status == ProductStatus.active)
        )
        if exclude_product_id:
            query = query.filter(Product.id != exclude_product_id)
        return query.limit(limit).all()
