import psycopg
from qdrant_client import QdrantClient


def check_postgres(host: str, port: int, db: str, user: str, password: str) -> dict:
    try:
        conn = psycopg.connect(
            host=host,
            port=port,
            dbname=db,
            user=user,
            password=password,
            connect_timeout=3,
        )
        with conn.cursor() as cur:
            cur.execute("SELECT 1;")
            cur.fetchone()
        conn.close()
        return {"ok": True, "message": "postgres reachable"}
    except Exception as e:
        return {"ok": False, "message": str(e)}


def check_qdrant(url: str, api_key: str = "") -> dict:
    try:
        client = QdrantClient(url=url, api_key=api_key or None, timeout=3.0)
        info = client.get_collections()
        return {
            "ok": True,
            "message": "qdrant reachable",
            "collections_count": len(info.collections),
        }
    except Exception as e:
        return {"ok": False, "message": str(e)}