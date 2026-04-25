"""
==========================================================================
 STEP 1: SIH Problem Statement Web Scraper
==========================================================================

 PURPOSE:
   Scrape ALL problem statements from https://www.sih.gov.in/sih2025PS
   The website uses jQuery DataTables with client-side pagination,
   so we need a real browser (Playwright) to interact with the page.

 WHY PLAYWRIGHT?
   - The SIH page loads a DataTable with jQuery. The full table is 
     server-rendered, but pagination is handled client-side.
   - A simple HTTP GET won't show us paginated rows.
   - Playwright automates a real Chromium browser headlessly.

 WHY BEAUTIFULSOUP?
   - Once we have the rendered HTML, BS4 is the fastest and most
     reliable way to parse and extract structured data from it.

 OUTPUT:
   data/sih_problem_statements.json — All problem statements with:
     - ps_number, title, description, category, theme, organization,
       ideas_count, deadline

 USAGE:
   python scraper.py
==========================================================================
"""

import asyncio
import json
import os
import re
import time
from pathlib import Path

from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.table import Table as RichTable

console = Console()

# Output directory
DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)
OUTPUT_FILE = DATA_DIR / "sih_problem_statements.json"

SIH_URL = "https://www.sih.gov.in/sih2025PS"


async def scrape_sih():
    """
    Main scraping function that:
    1. Launches headless Chromium via Playwright
    2. Navigates to SIH Problem Statements page
    3. Changes entries-per-page to 100 (to minimize pagination)
    4. Iterates through all pages, extracting row data + modal descriptions
    5. Saves everything to JSON
    """
    all_problems = []

    console.print("\n[bold cyan]🕷️  SIH Problem Statement Scraper[/bold cyan]")
    console.print("=" * 60)

    async with async_playwright() as p:
        # ------------------------------------------------------------------
        # STEP 1.1: Launch Browser
        # WHY: We need a real browser because DataTables renders pagination
        #      client-side with JavaScript. requests/urllib can't execute JS.
        # ------------------------------------------------------------------
        console.print("\n[yellow]Step 1.1:[/yellow] Launching headless Chromium browser...")
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )
        page = await context.new_page()

        # ------------------------------------------------------------------
        # STEP 1.2: Navigate to SIH Problem Statements Page
        # WHY: This is the single source of truth for all SIH 2025 PS.
        # ------------------------------------------------------------------
        console.print("[yellow]Step 1.2:[/yellow] Navigating to SIH Problem Statements page...")
        await page.goto(SIH_URL, wait_until="networkidle", timeout=60000)
        console.print("[green]  ✓[/green] Page loaded successfully")

        # Wait for the DataTable to fully initialize
        await page.wait_for_selector("#dataTablePS_wrapper", timeout=30000)
        console.print("[green]  ✓[/green] DataTable initialized")

        # ------------------------------------------------------------------
        # STEP 1.3: Set Entries to 100
        # WHY: Default is 10 entries/page → 28 pages to scrape.
        #      Setting to 100 → only 3 pages. Fewer page loads = faster + 
        #      less chance of rate-limiting or network errors.
        # ------------------------------------------------------------------
        console.print("[yellow]Step 1.3:[/yellow] Setting entries per page to 100...")
        await page.select_option('select[name="dataTablePS_length"]', "100")
        await page.wait_for_timeout(2000)  # Wait for table to re-render
        console.print("[green]  ✓[/green] Showing 100 entries per page")

        # ------------------------------------------------------------------
        # STEP 1.4: Determine Total Pages
        # WHY: We need to know when to stop paginating.
        # NOTE: DataTables on SIH has bInfo: false, so #dataTablePS_info
        #       may not exist. We try it first, then fall back to counting
        #       pagination buttons.
        # ------------------------------------------------------------------
        total_entries = 0
        info_el = await page.query_selector("#dataTablePS_info")
        if info_el:
            info_text = await info_el.text_content()
            total_match = re.search(r"of (\d+) entries", info_text or "")
            total_entries = int(total_match.group(1)) if total_match else 0
        
        if total_entries == 0:
            # Fallback: count pagination buttons to estimate total
            paginate_btns = await page.query_selector_all("#dataTablePS_paginate .paginate_button:not(.previous):not(.next)")
            num_page_btns = len(paginate_btns)
            if num_page_btns > 0:
                total_entries = num_page_btns * 100  # rough estimate
            else:
                total_entries = 300  # fallback estimate (~271 known PS)
        
        console.print(f"[cyan]  📊 Estimated Problem Statements: ~{total_entries}[/cyan]")

        page_num = 1
        total_pages = max((total_entries + 99) // 100, 1)  # ceiling division, at least 1

        # ------------------------------------------------------------------
        # STEP 1.5: Scrape All Pages
        # WHY: We must iterate through each page of the DataTable to get
        #      ALL problem statements, not just the first 100.
        # ------------------------------------------------------------------
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=console
        ) as progress:
            task = progress.add_task(
                f"Scraping pages ({total_pages} total)...",
                total=total_pages
            )

            while True:
                console.print(f"\n[yellow]Step 1.5.{page_num}:[/yellow] Scraping page {page_num}/{total_pages}...")

                # Get the full page HTML
                html_content = await page.content()
                soup = BeautifulSoup(html_content, "lxml")

                # ----------------------------------------------------------
                # STEP 1.5a: Extract Table Rows
                # WHY: Each <tr> in the DataTable body has 18 <td> cells
                #      (many hidden). The visible columns are:
                #        0:  S.No
                #        1:  Organization (visible)
                #        2:  Problem Statement Title (visible, with <a> link)
                #        13: Category (visible, e.g. "Software"/"Hardware")
                #        14: PS Number (visible, e.g. "SIH25001")
                #        15: Submitted Idea(s) Count (visible)
                #        16: Theme (visible, e.g. "MedTech / BioTech")
                #        17: Deadline for Idea Submission (visible)
                #      Hidden columns include:
                #        3:  Short PS number (e.g. "25001")
                #        5:  FULL DESCRIPTION (hidden in DOM!)
                #        6,7: Organization/Dept duplicates
                # ----------------------------------------------------------
                table = soup.find("table", {"id": "dataTablePS"})
                if not table:
                    console.print("[red]  ✗ DataTable not found![/red]")
                    break

                rows = table.find("tbody").find_all("tr") if table.find("tbody") else []
                console.print(f"[green]  ✓[/green] Found {len(rows)} rows on this page")

                for row in rows:
                    cells = row.find_all("td")
                    if len(cells) < 18:
                        # Fallback: skip rows that don't have the expected structure
                        console.print(f"[dim]  ⚠ Skipping row with {len(cells)} cells (expected 18)[/dim]")
                        continue

                    s_no = cells[0].get_text(strip=True)
                    organization = cells[1].get_text(strip=True)

                    # Title is in cell 2, inside an <a> tag
                    title_cell = cells[2]
                    title_link = title_cell.find("a")
                    title = title_link.get_text(strip=True) if title_link else title_cell.get_text(strip=True)

                    # ----------------------------------------------------------
                    # STEP 1.5b: Extract Description
                    # WHY: The FULL description is stored in a HIDDEN column
                    #      at index 5. This is embedded directly in the DOM,
                    #      so we don't need to open modals!
                    # ----------------------------------------------------------
                    description = cells[5].get_text(strip=True)

                    # If hidden description is empty, fall back to title
                    if not description:
                        description = title

                    # Visible columns at higher indices
                    category = cells[13].get_text(strip=True)
                    ps_number = cells[14].get_text(strip=True)
                    ideas_count = cells[15].get_text(strip=True)
                    theme = cells[16].get_text(strip=True)
                    deadline = cells[17].get_text(strip=True)

                    problem = {
                        "s_no": int(s_no) if s_no.isdigit() else s_no,
                        "ps_number": ps_number,
                        "title": title,
                        "description": description,
                        "category": category,
                        "theme": theme,
                        "organization": organization,
                        "ideas_count": ideas_count,
                        "deadline": deadline,
                    }
                    all_problems.append(problem)

                progress.update(task, advance=1)

                # ----------------------------------------------------------
                # STEP 1.5c: Check for Next Page
                # WHY: DataTables uses a "Next" button for pagination.
                #      We check if it's disabled (meaning we're on the last 
                #      page) before clicking it.
                # ----------------------------------------------------------
                next_btn = await page.query_selector("#dataTablePS_next")
                if next_btn:
                    next_classes = await next_btn.get_attribute("class") or ""
                    if "disabled" in next_classes:
                        console.print("[green]  ✓ Reached last page[/green]")
                        break
                    else:
                        await next_btn.click()
                        await page.wait_for_timeout(2000)
                        page_num += 1
                else:
                    break

        await browser.close()

    # ------------------------------------------------------------------
    # STEP 1.6: Description Stats
    # ------------------------------------------------------------------
    with_desc = sum(1 for p in all_problems if p["description"] != p["title"])
    console.print(f"\n[cyan]  📝 Problems with full descriptions: {with_desc}/{len(all_problems)}[/cyan]")

    # ------------------------------------------------------------------
    # STEP 1.7: Save to JSON
    # ------------------------------------------------------------------
    console.print(f"\n[yellow]Step 1.7:[/yellow] Saving {len(all_problems)} problem statements to JSON...")
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(all_problems, f, indent=2, ensure_ascii=False)
    console.print(f"[green]  ✓ Saved to {OUTPUT_FILE}[/green]")

    print_summary(all_problems)
    return all_problems


def print_summary(problems):
    """Print a nice summary table of scraped data"""
    table = RichTable(title="📊 SIH 2025 Scraping Summary")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    categories = {}
    themes = {}
    for p in problems:
        categories[p["category"]] = categories.get(p["category"], 0) + 1
        theme = p["theme"]
        themes[theme] = themes.get(theme, 0) + 1

    table.add_row("Total Problem Statements", str(len(problems)))
    for cat, count in sorted(categories.items()):
        table.add_row(f"  Category: {cat}", str(count))
    table.add_row("", "")
    table.add_row("Unique Themes", str(len(themes)))
    for theme, count in sorted(themes.items(), key=lambda x: -x[1])[:10]:
        table.add_row(f"  {theme}", str(count))

    with_desc = sum(1 for p in problems if len(p.get("description", "")) > 50)
    table.add_row("", "")
    table.add_row("With Full Description", f"{with_desc}/{len(problems)}")

    console.print(table)


if __name__ == "__main__":
    asyncio.run(scrape_sih())
