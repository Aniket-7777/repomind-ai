import asyncio

from app.ingestion.ingestion_service import ingestion_service


async def main():
    print("Starting repository ingestion...")

    result = await ingestion_service.ingest_repository(
        owner="psf",
        repo="requests",
        branch="main",
        max_files=5,
    )

    print("\nRepository ingestion completed.")
    print("Repository:", result["repository"])
    print("Branch:", result["branch"])

    print("\nIngestion summary:")
    for key, value in result["summary"].items():
        print(f"{key}: {value}")

    print("\nFailed files:")
    for failed_file in result["failed_files"]:
        print(failed_file)


if __name__ == "__main__":
    asyncio.run(main())
