"""Annotation-query mixin for HpoRepository.

Provides gene/disease/phenotype cross-queries backed by the ``gene_phenotype``,
``disease_phenotype``, and ``gene_disease`` tables built by the HPO ingest pipeline.

This module is split from ``repository.py`` to keep both files under 500 lines.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from hpo_link.data.pool import ReadOnlySqlitePool

#: gene -> disease rows with correlated scalar lookup for disease_name (uses
#: idx_dp_disease directly instead of materialising a full-table GROUP BY).
_DISEASES_FOR_GENE_SELECT = (
    "SELECT gd.ncbi_gene_id, gd.gene_symbol, gd.association_type, "
    "gd.disease_id, "
    "(SELECT dp.disease_name FROM disease_phenotype dp "
    "WHERE dp.database_id = gd.disease_id LIMIT 1) AS disease_name, "
    "gd.source "
    "FROM gene_disease gd "
)


def _hpo_filter_clause(
    column: str, ids: list[str], *, include_descendants: bool
) -> tuple[str, tuple[str, ...]]:
    """Build an HPO-id IN predicate (direct or expanded via ``hpo_closure``)."""
    if include_descendants:
        if len(ids) == 1:
            return (
                f"{column} IN (SELECT hpo_id FROM hpo_closure WHERE ancestor_id = ?)",  # noqa: S608
                (ids[0],),
            )
        placeholders = ", ".join("?" for _ in ids)
        return (
            f"{column} IN (SELECT hpo_id FROM hpo_closure WHERE ancestor_id IN ({placeholders}))",  # noqa: S608
            tuple(ids),
        )
    placeholders = ", ".join("?" for _ in ids)
    return f"{column} IN ({placeholders})", tuple(ids)


class AnnotationsMixin:
    """Mixin that adds annotation queries to :class:`HpoRepository`.

    Expects ``self._pool`` to be a :class:`ReadOnlySqlitePool` (provided by the
    host class constructor). No additional state is required.
    """

    _pool: ReadOnlySqlitePool

    # -- gene -> phenotype -----------------------------------------------------

    def phenotypes_for_gene(
        self,
        kind: str,
        value: str,
        limit: int,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """HPO phenotypes annotated to a gene."""
        col = "ncbi_gene_id" if kind == "ncbi" else "gene_symbol_upper"
        val = value if kind == "ncbi" else value.upper()
        rows = self._pool.fetchall(
            f"SELECT gp.ncbi_gene_id, gp.gene_symbol, gp.hpo_id, t.name, "  # noqa: S608
            f"gp.frequency, gp.disease_id "
            f"FROM gene_phenotype gp LEFT JOIN term t ON t.hpo_id = gp.hpo_id "
            f"WHERE gp.{col} = ? ORDER BY gp.hpo_id LIMIT ? OFFSET ?",
            (val, limit, offset),
        )
        return [dict(r) for r in rows]

    def count_phenotypes_for_gene(self, kind: str, value: str) -> int:
        """Total HPO phenotypes annotated to a gene (for pagination)."""
        col = "ncbi_gene_id" if kind == "ncbi" else "gene_symbol_upper"
        val = value if kind == "ncbi" else value.upper()
        row = self._pool.fetchone(
            f"SELECT COUNT(*) AS n FROM gene_phenotype WHERE {col} = ?",  # noqa: S608
            (val,),
        )
        return int(row["n"]) if row is not None else 0

    # -- phenotype -> gene -----------------------------------------------------

    def genes_for_phenotype(
        self,
        hpo_ids: list[str] | set[str],
        limit: int,
        offset: int = 0,
        *,
        include_descendants: bool = False,
    ) -> list[dict[str, Any]]:
        """Distinct genes annotated to any of the given HPO ids (or their closure)."""
        ids = list(hpo_ids)
        if not ids:
            return []
        clause, params = _hpo_filter_clause(
            "gp.hpo_id", ids, include_descendants=include_descendants
        )
        rows = self._pool.fetchall(
            f"SELECT DISTINCT gp.ncbi_gene_id, gp.gene_symbol "  # noqa: S608
            f"FROM gene_phenotype gp "
            # HPO ships "-" as the symbol of a few genes: list those last, not first.
            f"WHERE {clause} "
            f"ORDER BY gp.gene_symbol = '-', gp.gene_symbol LIMIT ? OFFSET ?",
            (*params, limit, offset),
        )
        return [dict(r) for r in rows]

    def count_genes_for_phenotype(
        self,
        hpo_ids: list[str] | set[str],
        *,
        include_descendants: bool = False,
    ) -> int:
        """Total distinct genes annotated to any of the given HPO ids (or their closure)."""
        ids = list(hpo_ids)
        if not ids:
            return 0
        clause, params = _hpo_filter_clause("hpo_id", ids, include_descendants=include_descendants)
        row = self._pool.fetchone(
            f"SELECT COUNT(DISTINCT ncbi_gene_id) AS n FROM gene_phenotype WHERE {clause}",  # noqa: S608
            params,
        )
        return int(row["n"]) if row is not None else 0

    # -- disease -> phenotype --------------------------------------------------

    def phenotypes_for_disease(
        self,
        disease_id: str,
        limit: int,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """HPO phenotypes annotated to a disease (from HPOA)."""
        rows = self._pool.fetchall(
            "SELECT dp.database_id, dp.disease_name, dp.hpo_id, t.name, "
            "dp.qualifier, dp.reference, dp.evidence, dp.onset, dp.frequency, "
            "dp.frequency_hpo, dp.frequency_ratio, dp.frequency_percent, "
            "dp.sex, dp.modifier, dp.aspect, dp.biocuration "
            "FROM disease_phenotype dp LEFT JOIN term t ON t.hpo_id = dp.hpo_id "
            "WHERE dp.database_id = ? ORDER BY dp.hpo_id LIMIT ? OFFSET ?",
            (disease_id, limit, offset),
        )
        return [dict(r) for r in rows]

    def count_phenotypes_for_disease(self, disease_id: str) -> int:
        """Total HPO phenotypes annotated to a disease (for pagination)."""
        row = self._pool.fetchone(
            "SELECT COUNT(*) AS n FROM disease_phenotype WHERE database_id = ?",
            (disease_id,),
        )
        return int(row["n"]) if row is not None else 0

    # -- phenotype -> disease --------------------------------------------------

    def diseases_for_phenotype(
        self,
        hpo_ids: list[str] | set[str],
        limit: int,
        offset: int = 0,
        *,
        include_descendants: bool = False,
    ) -> list[dict[str, Any]]:
        """Distinct diseases annotated to any of the given HPO ids (or their closure).

        HPOA ``NOT`` rows record that a disease lacks the phenotype, so they never match.
        """
        ids = list(hpo_ids)
        if not ids:
            return []
        clause, params = _hpo_filter_clause(
            "dp.hpo_id", ids, include_descendants=include_descendants
        )
        rows = self._pool.fetchall(
            f"SELECT DISTINCT dp.database_id, dp.disease_name "  # noqa: S608
            f"FROM disease_phenotype dp "
            f"WHERE {clause} AND dp.qualifier IS NOT 'NOT' "
            f"ORDER BY dp.database_id LIMIT ? OFFSET ?",
            (*params, limit, offset),
        )
        return [dict(r) for r in rows]

    def count_diseases_for_phenotype(
        self,
        hpo_ids: list[str] | set[str],
        *,
        include_descendants: bool = False,
    ) -> int:
        """Total distinct diseases annotated to any of the given HPO ids (or their closure)."""
        ids = list(hpo_ids)
        if not ids:
            return 0
        clause, params = _hpo_filter_clause("hpo_id", ids, include_descendants=include_descendants)
        row = self._pool.fetchone(
            f"SELECT COUNT(DISTINCT database_id) AS n FROM disease_phenotype "  # noqa: S608
            f"WHERE {clause} AND qualifier IS NOT 'NOT'",
            params,
        )
        return int(row["n"]) if row is not None else 0

    # -- disease -> gene -------------------------------------------------------

    def genes_for_disease(
        self,
        disease_id: str,
        limit: int,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Genes associated with a disease (from gene_disease table)."""
        rows = self._pool.fetchall(
            "SELECT gd.ncbi_gene_id, gd.gene_symbol, gd.association_type, "
            "gd.disease_id, gd.source "
            "FROM gene_disease gd "
            "WHERE gd.disease_id = ? ORDER BY gd.gene_symbol = '-', gd.gene_symbol "
            "LIMIT ? OFFSET ?",
            (disease_id, limit, offset),
        )
        return [dict(r) for r in rows]

    def count_genes_for_disease(self, disease_id: str) -> int:
        """Total genes associated with a disease (for pagination)."""
        row = self._pool.fetchone(
            "SELECT COUNT(*) AS n FROM gene_disease WHERE disease_id = ?",
            (disease_id,),
        )
        return int(row["n"]) if row is not None else 0

    # -- gene -> disease -------------------------------------------------------

    def diseases_for_gene(
        self,
        kind: str,
        value: str,
        limit: int,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Diseases associated with a gene (from gene_disease table)."""
        if kind == "symbol":
            rows = self._pool.fetchall(
                _DISEASES_FOR_GENE_SELECT
                + "WHERE gd.gene_symbol_upper = ? ORDER BY gd.disease_id LIMIT ? OFFSET ?",
                (value.upper(), limit, offset),
            )
        else:
            # Accept both bare "5080" and prefixed "NCBIGene:5080"
            ncbi_bare = value.removeprefix("NCBIGene:")
            ncbi_prefixed = f"NCBIGene:{ncbi_bare}"
            rows = self._pool.fetchall(
                _DISEASES_FOR_GENE_SELECT
                + "WHERE gd.ncbi_gene_id IN (?, ?) ORDER BY gd.disease_id LIMIT ? OFFSET ?",
                (ncbi_bare, ncbi_prefixed, limit, offset),
            )
        return [dict(r) for r in rows]

    def count_diseases_for_gene(self, kind: str, value: str) -> int:
        """Total diseases associated with a gene (for pagination)."""
        if kind == "symbol":
            row = self._pool.fetchone(
                "SELECT COUNT(*) AS n FROM gene_disease WHERE gene_symbol_upper = ?",
                (value.upper(),),
            )
            return int(row["n"]) if row is not None else 0
        ncbi_bare = value.removeprefix("NCBIGene:")
        ncbi_prefixed = f"NCBIGene:{ncbi_bare}"
        row = self._pool.fetchone(
            "SELECT COUNT(*) AS n FROM gene_disease WHERE ncbi_gene_id IN (?, ?)",
            (ncbi_bare, ncbi_prefixed),
        )
        return int(row["n"]) if row is not None else 0
