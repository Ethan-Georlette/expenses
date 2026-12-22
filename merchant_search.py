from ddgs import DDGS
from ddgs.exceptions import DDGSException


def search_merchant(merchant: str) -> list[dict]:
    query = f"{merchant} Israel"

    try:
        results = DDGS(timeout=10).text(
            query,
            region="il-he",
            max_results=3,
            backend="auto",
        )

        return [
            {
                "title": result["title"],
                "description": result["body"][:300],
            }
            for result in results
        ]

    except DDGSException as error:
        print(f"Search failed: {error}")
        return []


if __name__ == "__main__":

    print(search_merchant("Yochananof"))
    print(search_merchant("ksp"))
