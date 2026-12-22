import argparse
import asyncio
import json
import uuid

from app.db.session import dispose_engine, get_session_factory
from app.embeddings.hash_embedder import HashEmbedder
from app.services.review import ReviewService


async def _run(org_id: uuid.UUID, item_type: str | None) -> None:
    factory = get_session_factory()
    try:
        async with factory() as session:
            service = ReviewService(session, HashEmbedder())
            result = await service.compute_kappa_for_org(org_id, item_type=item_type)
            print(
                json.dumps(
                    {
                        "org_id": str(org_id),
                        "item_type": item_type,
                        "kappa": result.kappa,
                        "sample_size": result.sample_size,
                        "observed_agreement": result.observed_agreement,
                        "expected_agreement": result.expected_agreement,
                        "reason": result.reason,
                    },
                    indent=2,
                )
            )
    finally:
        await dispose_engine()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--org-id", required=True)
    parser.add_argument("--item-type", default=None)
    args = parser.parse_args()
    asyncio.run(_run(uuid.UUID(args.org_id), args.item_type))


if __name__ == "__main__":
    main()
