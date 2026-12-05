"""Command line entry: `atlas <stage>`. Stages are re-runnable and skip unchanged inputs."""
from typing import Annotated

import typer

app = typer.Typer(no_args_is_help=True)


@app.command()
def scrape(
    lok_sabha: Annotated[list[int], typer.Option(help="Pilot: 3rd and 16th")] = (3, 16),
):
    """Fetch debate PDFs and metadata, 1 request/second, into data/raw with a manifest."""
    raise typer.Exit("scrape: not built yet (pilot step 1)")


@app.command()
def extract():
    """Text layer or OCR per page, with a quality score."""
    raise typer.Exit("extract: not built yet")


if __name__ == "__main__":
    app()
