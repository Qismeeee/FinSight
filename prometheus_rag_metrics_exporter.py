"""
Prometheus Metrics Exporter cho RAG Evaluation Metrics
Exports Recall@K, MRR, Human Rating từ DB lên Prometheus
"""

from prometheus_client import Gauge, Histogram, start_http_server
import time
import asyncpg
import os
from typing import Dict, Any
import asyncio

# Prometheus metrics
RAG_RECALL_AT_K = Gauge(
    'rag_recall_at_k',
    'RAG Recall@K metric',
    ['k', 'category']
)

RAG_MRR = Gauge(
    'rag_mrr',
    'RAG Mean Reciprocal Rank',
    ['category']
)

RAG_HUMAN_RATING = Gauge(
    'rag_human_rating',
    'Human rating for RAG answers (0-1)',
    ['category']
)

RAG_LATENCY = Histogram(
    'rag_query_latency_seconds',
    'RAG query latency in seconds',
    ['category'],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0]
)

RAG_LATENCY_P95 = Gauge(
    'rag_query_latency_p95_seconds',
    'RAG query latency p95 in seconds',
    ['category']
)

RAG_CITATIONS_COUNT = Gauge(
    'rag_citations_count',
    'Number of citations per query',
    ['category']
)

RAG_AVG_RERANK_SCORE = Gauge(
    'rag_avg_rerank_score',
    'Average rerank score of retrieved chunks',
    ['category']
)

RAG_CITATIONS_AVG_RELEVANCE = Gauge(
    'rag_citations_avg_relevance',
    'Average relevance score of citations',
    ['category']
)

RAG_NO_RESULTS_RATE = Gauge(
    'rag_no_results_rate',
    'Rate of queries with no citations',
    ['category']
)

RAG_CACHE_HIT_RATE = Gauge(
    'rag_cache_hit_rate',
    'Rate of queries served from cache',
    ['category']
)

# Database config - read from environment or use default
DB_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://fin_ed_user:CHANGE_ME_FIN_ED@postgres:5432/finsight"
)


async def fetch_evaluation_metrics() -> Dict[str, Any]:
    """Fetch latest evaluation metrics from database"""
    try:
        conn = await asyncpg.connect(DB_URL)

        # Check if recall columns exist
        recall_columns_exist = await conn.fetchval("""
            SELECT COUNT(*) = 2
            FROM information_schema.columns
            WHERE table_schema = 'fin_ed'
              AND table_name = 'rag_evaluations'
              AND column_name IN ('recall_at_5', 'recall_at_10')
        """)

        # Build query based on available columns
        recall_select = """
                    AVG(COALESCE(recall_at_5, 0)) as avg_recall_5,
                    AVG(COALESCE(recall_at_10, 0)) as avg_recall_10,
        """ if recall_columns_exist else """
                    0.0 as avg_recall_5,
                    0.0 as avg_recall_10,
        """

        # Get latest run metrics with p95 latency and production metrics
        row = await conn.fetchrow(f"""
            WITH stats AS (
            SELECT 
                    {recall_select}
                    AVG(COALESCE(mrr_at_10, 0)) as avg_mrr,
                AVG(total_time_ms) / 1000.0 as avg_latency_sec,
                    AVG(COALESCE(avg_rerank_score, 0)) as avg_rerank_score,
                    AVG(COALESCE(citations_avg_relevance, 0)) as avg_citations_relevance,
                    COUNT(*) as total_queries,
                    COUNT(*) FILTER (WHERE has_results = false) as no_results_count,
                    COUNT(*) FILTER (WHERE cache_hit = true) as cache_hit_count
                FROM fin_ed.rag_evaluations
                WHERE created_at >= NOW() - INTERVAL '1 hour'
            ),
            p95_stats AS (
                SELECT 
                    percentile_cont(0.95) WITHIN GROUP (ORDER BY total_time_ms) / 1000.0 as p95_latency_sec
            FROM fin_ed.rag_evaluations
            WHERE created_at >= NOW() - INTERVAL '1 hour'
            )
            SELECT s.*, p.p95_latency_sec
            FROM stats s, p95_stats p
        """)

        # Get per-category metrics with p95 and production metrics
        category_recall_select = """
                AVG(COALESCE(recall_at_5, 0)) as avg_recall_5,
        """ if recall_columns_exist else """
                0.0 as avg_recall_5,
        """

        category_rows = await conn.fetch(f"""
            SELECT 
                COALESCE(query_category, 'unknown') as category,
                {category_recall_select}
                AVG(COALESCE(mrr_at_10, 0)) as avg_mrr,
                AVG(total_time_ms) / 1000.0 as avg_latency_sec,
                percentile_cont(0.95) WITHIN GROUP (ORDER BY total_time_ms) / 1000.0 as p95_latency_sec,
                AVG(COALESCE(avg_rerank_score, 0)) as avg_rerank_score,
                AVG(COALESCE(citations_avg_relevance, 0)) as avg_citations_relevance,
                COUNT(*) as total_queries,
                COUNT(*) FILTER (WHERE has_results = false) as no_results_count,
                COUNT(*) FILTER (WHERE cache_hit = true) as cache_hit_count
            FROM fin_ed.rag_evaluations
            WHERE created_at >= NOW() - INTERVAL '1 hour'
            GROUP BY query_category
        """)

        await conn.close()

        total_queries = row['total_queries'] or 0
        no_results_count = row['no_results_count'] or 0
        cache_hit_count = row['cache_hit_count'] or 0

        return {
            "overall": {
                "recall_at_5": float(row['avg_recall_5']) if row['avg_recall_5'] else 0.0,
                "recall_at_10": float(row['avg_recall_10']) if row['avg_recall_10'] else 0.0,
                "mrr": float(row['avg_mrr']) if row['avg_mrr'] else 0.0,
                "latency": float(row['avg_latency_sec']) if row['avg_latency_sec'] else 0.0,
                "p95_latency": float(row['p95_latency_sec']) if row['p95_latency_sec'] else 0.0,
                "avg_rerank_score": float(row['avg_rerank_score']) if row['avg_rerank_score'] else 0.0,
                "avg_citations_relevance": float(row['avg_citations_relevance']) if row['avg_citations_relevance'] else 0.0,
                "no_results_rate": float(no_results_count) / total_queries if total_queries > 0 else 0.0,
                "cache_hit_rate": float(cache_hit_count) / total_queries if total_queries > 0 else 0.0,
                "total_queries": total_queries
            },
            "by_category": {
                r['category']: {
                    "recall_at_5": float(r['avg_recall_5']) if r['avg_recall_5'] else 0.0,
                    "mrr": float(r['avg_mrr']) if r['avg_mrr'] else 0.0,
                    "latency": float(r['avg_latency_sec']) if r['avg_latency_sec'] else 0.0,
                    "p95_latency": float(r['p95_latency_sec']) if r['p95_latency_sec'] else 0.0,
                    "avg_rerank_score": float(r['avg_rerank_score']) if r['avg_rerank_score'] else 0.0,
                    "avg_citations_relevance": float(r['avg_citations_relevance']) if r['avg_citations_relevance'] else 0.0,
                    "no_results_rate": float(r['no_results_count'] or 0) / (r['total_queries'] or 1) if r['total_queries'] else 0.0,
                    "cache_hit_rate": float(r['cache_hit_count'] or 0) / (r['total_queries'] or 1) if r['total_queries'] else 0.0
                }
                for r in category_rows
            }
        }
    except Exception as e:
        # Be defensive and avoid noisy stack traces in long-running exporter.
        # ConnectionRefusedError / transient network errors are expected when
        # Postgres restarts; we log them succinctly and retry on next cycle.
        import traceback
        from asyncpg import CannotConnectNowError

        db_target = DB_URL.split("@")[1] if "@" in DB_URL else DB_URL

        if isinstance(e, (ConnectionRefusedError, CannotConnectNowError)):
            print(f"⚠️  DB connection issue while fetching metrics: {e} (target={db_target})")
        else:
            error_msg = f"Error fetching metrics: {e}"
            print(error_msg)
            print(f"DB_URL: {db_target}")
            print(traceback.format_exc())

        # Return empty metrics so the caller can continue gracefully.
        return {"overall": {}, "by_category": {}}


async def update_prometheus_metrics():
    """Update Prometheus metrics từ database"""
    while True:
        try:
            metrics = await fetch_evaluation_metrics()

            # Update overall metrics
            if metrics["overall"]:
                overall = metrics["overall"]
                RAG_RECALL_AT_K.labels(k='5', category='overall').set(
                    overall.get("recall_at_5", 0.0))
                RAG_RECALL_AT_K.labels(k='10', category='overall').set(
                    overall.get("recall_at_10", 0.0))
                RAG_MRR.labels(category='overall').set(overall.get("mrr", 0.0))
                RAG_LATENCY.labels(category='overall').observe(
                    overall.get("latency", 0.0))
                RAG_LATENCY_P95.labels(category='overall').set(
                    overall.get("p95_latency", 0.0))
                RAG_AVG_RERANK_SCORE.labels(category='overall').set(
                    overall.get("avg_rerank_score", 0.0))
                RAG_CITATIONS_AVG_RELEVANCE.labels(category='overall').set(
                    overall.get("avg_citations_relevance", 0.0))
                RAG_NO_RESULTS_RATE.labels(category='overall').set(
                    overall.get("no_results_rate", 0.0))
                RAG_CACHE_HIT_RATE.labels(category='overall').set(
                    overall.get("cache_hit_rate", 0.0))

            # Update per-category metrics
            for category, cat_metrics in metrics["by_category"].items():
                RAG_RECALL_AT_K.labels(k='5', category=category).set(
                    cat_metrics.get("recall_at_5", 0.0))
                RAG_RECALL_AT_K.labels(k='10', category=category).set(
                    cat_metrics.get("recall_at_10", 0.0))
                RAG_MRR.labels(category=category).set(
                    cat_metrics.get("mrr", 0.0))
                RAG_LATENCY.labels(category=category).observe(
                    cat_metrics.get("latency", 0.0))
                RAG_LATENCY_P95.labels(category=category).set(
                    cat_metrics.get("p95_latency", 0.0))
                RAG_AVG_RERANK_SCORE.labels(category=category).set(
                    cat_metrics.get("avg_rerank_score", 0.0))
                RAG_CITATIONS_AVG_RELEVANCE.labels(category=category).set(
                    cat_metrics.get("avg_citations_relevance", 0.0))
                RAG_NO_RESULTS_RATE.labels(category=category).set(
                    cat_metrics.get("no_results_rate", 0.0))
                RAG_CACHE_HIT_RATE.labels(category=category).set(
                    cat_metrics.get("cache_hit_rate", 0.0))

            print(f"✅ Metrics updated at {time.strftime('%H:%M:%S')}")

        except Exception as e:
            print(f"❌ Error updating metrics: {e}")

        await asyncio.sleep(30)  # Update every 30 seconds


def main():
    """Start Prometheus metrics exporter"""
    print("="*60)
    print("PROMETHEUS RAG METRICS EXPORTER")
    print("="*60)
    port = int(os.environ.get("METRICS_PORT", "8004"))
    print(f"\nStarting HTTP server on port {port}...")
    print(f"Metrics endpoint: http://localhost:{port}/metrics")
    print("\nPress Ctrl+C to stop")

    # Start Prometheus HTTP server
    port = int(os.environ.get("METRICS_PORT", "8004"))
    start_http_server(port)

    # Start metrics update loop
    try:
        asyncio.run(update_prometheus_metrics())
    except KeyboardInterrupt:
        print("\n✅ Exporter stopped")


if __name__ == "__main__":
    main()
