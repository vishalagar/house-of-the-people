"""Command line entry: `atlas <stage>`. Stages are re-runnable and skip unchanged inputs."""
import logging
from typing import Annotated

import typer

app = typer.Typer(no_args_is_help=True)


@app.command()
def scrape(
    lok_sabha: Annotated[list[int], typer.Option(help="Lok Sabha number, repeatable")] = [3, 16],  # noqa: B006
    collection: Annotated[str, typer.Option(help="original, english or hindi")] = "original",
    limit: Annotated[int | None, typer.Option(help="Only the first N sittings per Lok Sabha")] = None,
    metadata_only: Annotated[bool, typer.Option(help="List sittings, fetch no PDFs")] = False,
    refresh_listing: Annotated[bool, typer.Option(help="Re-list sittings from the API")] = False,
    min_free_gb: Annotated[float, typer.Option(help="Stop when the disk has less free")] = 5.0,
):
    """Fetch debate PDFs and metadata, 1 request/second, into data/raw with a manifest."""
    from atlas.paths import RAW
    from atlas.scrape.crawl import crawl
    from atlas.scrape.eparlib import COLLECTIONS
    from atlas.scrape.polite import PoliteClient

    if collection not in COLLECTIONS:
        raise typer.BadParameter(f"collection must be one of {sorted(COLLECTIONS)}")
    if any(n < 1 or n > 18 for n in lok_sabha):
        raise typer.BadParameter("Lok Sabha numbers run from 1 to 18")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    client = PoliteClient()
    try:
        for n in lok_sabha:
            stats = crawl(
                client, RAW, n, collection, limit, metadata_only, refresh_listing, min_free_gb
            )
            typer.echo(
                f"LS{n}: {stats.sittings} sittings, fetched {stats.fetched} files "
                f"({stats.bytes / 1e6:.1f} MB), skipped {stats.skipped}, failed {stats.failed}"
            )
    finally:
        client.close()


@app.command()
def extract():
    """Text layer or OCR per page, with a quality score."""
    raise typer.Exit("extract: not built yet")


if __name__ == "__main__":
    app()
