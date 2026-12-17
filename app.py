import time
from datetime import datetime
import pandas as pd
import streamlit as st
from playwright.sync_api import sync_playwright, Page, TimeoutError as PlaywrightTimeout

DYNAMICS_URL_PART = "PurchVendorPortalConfirmedOpenOrders"


def normalize_date(date_str: str):
    """Replaces hyphens with slashes and validates MM/DD/YYYY format."""
    cleaned = date_str.strip().replace("-", "/")
    try:
        dt = datetime.strptime(cleaned, "%m/%d/%Y")
        return dt.strftime("%m/%d/%Y")
    except ValueError:
        return None


def parse_rows(raw_text: str):
    """Parses pasted lines (tab, comma, or space separated) into (PO, MM/DD/YYYY) pairs."""
    items = []
    for line in raw_text.strip().splitlines():
        line = line.strip()
        if not line:
            continue

        if "\t" in line:
            parts = [p.strip() for p in line.split("\t") if p.strip()]
        elif "," in line:
            parts = [p.strip() for p in line.split(",") if p.strip()]
        else:
            parts = [p.strip() for p in line.split() if p.strip()]

        if len(parts) < 2:
            items.append((line, "", None, "Invalid row (need PO and Date)"))
            continue

        po_num, raw_date = parts[0], parts[1]
        formatted_date = normalize_date(raw_date)
        if not formatted_date:
            items.append((po_num, raw_date, None, f"Invalid date (use MM/DD/YYYY): {raw_date}"))
        else:
            items.append((po_num, raw_date, formatted_date, "Ready"))
    return items


def get_dynamics_page(playwright):
    """Connects to Chrome on port 9222 and finds the Dynamics 365 tab."""
    browser = playwright.chromium.connect_over_cdp("http://127.0.0.1:9222")
    for context in browser.contexts:
        for page in context.pages:
            if DYNAMICS_URL_PART.lower() in page.url.lower():
                page.bring_to_front()
                return browser, page
    raise RuntimeError("Dynamics 365 tab not found. Open the Purchase Orders page in Chrome first.")


def locate_search_input(page: Page):
    """Locates the PO filter input on the left sidebar by screen position."""
    inputs = page.locator('input[type="text"], input:not([type])')
    count = inputs.count()

    for i in range(count):
        inp = inputs.nth(i)
        try:
            if not inp.is_visible():
                continue
            box = inp.bounding_box()
            if not box:
                continue

            if box["x"] < 350 and 80 < box["y"] < 350 and box["width"] > 80:
                return inp
        except Exception:
            continue

    fallback_selectors = [
        'div[data-dyn-role="NavigationList"] input',
        '.navigationList input',
        'input[data-dyn-controlname*="QuickFilter" i]',
        'input[aria-label*="Filter" i]',
    ]
    for sel in fallback_selectors:
        locator = page.locator(sel).first
        try:
            if locator.is_visible(timeout=1000):
                return locator
        except Exception:
            continue

    raise TimeoutError("Could not locate the left 'Filter' input box on the screen.")


def locate_ex_factory_input(page: Page):
    """Finds the visible Ex. factory date input using its exact Dynamics control name."""
    selectors = [
        'div[id*="DXC_ExShipDate"] input:visible',
        'input[id*="DXC_ExShipDate"]:visible',
        'input[aria-labelledby*="DXC_ExShipDate_label"]:visible',
    ]
    for sel in selectors:
        loc = page.locator(sel).first
        try:
            loc.wait_for(state="visible", timeout=5000)
            return loc
        except PlaywrightTimeout:
            continue

    raise TimeoutError("Could not locate the visible 'DXC_ExShipDate' input box.")


def confirm_yes_popup(page: Page, timeout_ms: int = 6000):
    """Clicks 'Yes' on Dynamics confirmation popups (e.g. 'Update Ex. factory date on lines?')."""
    selectors = [
        'button[data-dyn-controlname="CommandButton"]:has-text("Yes"):visible',
        'button.button-isDefault:has-text("Yes"):visible',
        'button:has-text("Yes"):visible',
    ]
    for sel in selectors:
        btn = page.locator(sel).last
        try:
            btn.wait_for(state="visible", timeout=timeout_ms)
            btn.click()
            time.sleep(0.8)
            return True
        except PlaywrightTimeout:
            continue
    return False


def wait_for_dynamics_idle(page: Page, timeout_ms: int = 10000):
    """Waits for Dynamics 365 blocking overlays/spinners to disappear."""
    overlay = page.locator('#ShellBlockingDiv, .blocking-overlay, [data-dyn-role="BlockingOverlay"]')
    try:
        if overlay.first.is_visible():
            overlay.first.wait_for(state="hidden", timeout=timeout_ms)
    except Exception:
        pass


def click_accept_with_changes(page: Page):
    """Clicks the active, visible 'Accept with changes' button or finds it in '...' overflow."""
    wait_for_dynamics_idle(page)

    # Target the exact Dynamics control name and ignore cached/hidden form instances
    primary_selector = (
        'button[data-dyn-controlname="PurchaseOrderResponseAcknowledgeChange"]:visible, '
        'button[id*="PurchaseOrderResponseAcknowledgeChange"]:visible, '
        'button:has-text("Accept with changes"):visible'
    )
    accept_btn = page.locator(primary_selector).last

    # Give D365 a moment to render/enable the action pane after line updates
    try:
        accept_btn.wait_for(state="visible", timeout=3000)
        accept_btn.scroll_into_view_if_needed()
        accept_btn.click()
        return
    except PlaywrightTimeout:
        pass

    # Fallback: Open the '...' overflow menu on the active action pane if window is narrow
    more_btn = page.locator(
        'button[aria-label*="More" i]:visible, button:has-text("..."):visible'
    ).last
    if more_btn.is_visible():
        more_btn.click()
        time.sleep(0.5)

    menu_accept = page.locator(
        '[role="menuitem"]:has-text("Accept with changes"):visible, '
        'button:has-text("Accept with changes"):visible'
    ).last
    menu_accept.wait_for(state="visible", timeout=8000)
    menu_accept.click()


def click_dialog_ok(page: Page):
    """Clicks the blue 'OK' button on the 'Accept with changes' slide-out dialog."""
    selectors = [
        'button[id$="_CommandButton"]:has-text("OK"):visible',
        'button[data-dyn-controlname="CommandButton"]:has-text("OK"):visible',
        'button.button-isDefault:has-text("OK"):visible',
        'button:has-text("OK"):visible',
    ]
    for sel in selectors:
        ok_btn = page.locator(sel).last
        try:
            ok_btn.wait_for(state="visible", timeout=4000)
            ok_btn.click()
            time.sleep(0.8)
            return
        except PlaywrightTimeout:
            continue

    raise TimeoutError("Could not locate the 'OK' button on the 'Accept with changes' panel.")


def recover_to_search_page(page: Page):
    """Returns to 'Open confirmed purchase orders' if a PO fails mid-way."""
    try:
        if page.get_by_text("Open confirmed purchase orders", exact=False).first.is_visible():
            return

        # Dismiss any open Yes/No popup first
        no_btn = page.locator('button:has-text("No"):visible').last
        if no_btn.is_visible():
            no_btn.click()
            time.sleep(0.5)

        # Close any open slide-out panel
        cancel_btn = page.locator('button[data-dyn-controlname="CommandButtonCancel"]:visible, button:has-text("Cancel"):visible').last
        if cancel_btn.is_visible():
            cancel_btn.click()
            time.sleep(0.5)

        back_btn = page.locator('button[data-dyn-controlname="SystemDefinedCloseButton"], button[aria-label*="Back" i]').first
        if back_btn.is_visible():
            back_btn.click()
        else:
            page.keyboard.press("Alt+ArrowLeft")

        confirm_yes_popup(page, timeout_ms=2000)

        page.get_by_text("Open confirmed purchase orders", exact=False).first.wait_for(state="visible", timeout=15000)
        time.sleep(1.0)
    except Exception:
        pass


def process_single_po(page: Page, po_num: str, target_date: str):
    """Searches a PO, clicks Suggest changes, updates Ex. factory date, and accepts."""
    # 1. Search PO in left search bar
    search_box = locate_search_input(page)
    search_box.click()
    page.keyboard.press("Control+A")
    page.keyboard.press("Backspace")
    search_box.fill(po_num)
    page.keyboard.press("Enter")
    time.sleep(1.5)

    # 2. Select the matching PO on the left list
    po_item = page.get_by_text(po_num, exact=True).first
    po_item.wait_for(state="visible", timeout=10000)
    po_item.click()
    time.sleep(1.0)

    # 3. Click 'Suggest changes' on the top action bar
    suggest_btn = page.locator('button:has-text("Suggest changes"):visible').first
    suggest_btn.wait_for(state="visible", timeout=10000)
    suggest_btn.click()

    # 4. Wait for 'Purchase order response' page to load
    page.get_by_text("Purchase order response", exact=True).first.wait_for(state="visible", timeout=15000)
    time.sleep(1.0)

    # 5. Locate 'Ex. factory date' input and update it
    date_input = locate_ex_factory_input(page)
    date_input.click()
    page.keyboard.press("Control+A")
    page.keyboard.press("Backspace")
    date_input.type(target_date, delay=40)
    page.keyboard.press("Tab")
    time.sleep(0.3)
    page.keyboard.press("Tab")

    # 6. Click 'Yes' on the 'Update Ex. factory date on lines?' popup
    confirm_yes_popup(page, timeout_ms=6000)

    # 7. Click 'Accept with changes' on the top action bar
    click_accept_with_changes(page)
    time.sleep(0.8)

    # 8. Click 'OK' on the 'Accept with changes' right slide-out panel
    click_dialog_ok(page)

    # Handle any additional confirmation popup if Dynamics shows one
    confirm_yes_popup(page, timeout_ms=2500)

    # 9. Wait until we return to the main 'Open confirmed purchase orders' page
    page.get_by_text("Open confirmed purchase orders", exact=False).first.wait_for(state="visible", timeout=20000)
    time.sleep(1.0)


# ---------------- STREAMLIT UI ----------------
st.set_page_config(page_title="Dynamics PO Date Updater", layout="centered")
st.title("Dynamics 365 — Ex. Factory Date Updater")

st.info("Please enter dates in **MM/DD/YYYY** format (e.g., `12/17/2026`). Hyphens like `12-17-2026` will be automatically converted to `12/17/2026`.")

raw_input = st.text_area(
    "Paste PO Numbers and Dates (copy 2 columns directly from Excel):",
    height=200,
    placeholder="PO478725\t12/17/2026\nPO478818\t12-20-2026",
)

if st.button("Start Automation", type="primary"):
    parsed = parse_rows(raw_input)
    if not parsed:
        st.warning("Please paste at least one PO number and date.")
        st.stop()

    results = []
    updated_count = 0
    failed_count = 0
    total = len(parsed)

    progress_bar = st.progress(0)
    status_box = st.empty()

    # Live counters
    col1, col2, col3 = st.columns(3)
    m_updated = col1.empty()
    m_failed = col2.empty()
    m_processed = col3.empty()

    m_updated.metric("Updated", 0)
    m_failed.metric("Failed", 0)
    m_processed.metric("Processed", f"0 / {total}")

    table_placeholder = st.empty()

    try:
        with sync_playwright() as p:
            browser, page = get_dynamics_page(p)

            for idx, (po_num, raw_date, target_date, parse_status) in enumerate(parsed, start=1):
                if parse_status != "Ready":
                    failed_count += 1
                    results.append({"PO Number": po_num, "Input Date": raw_date, "Dynamics Date": "-", "Status": parse_status})
                else:
                    status_box.info(f"Processing ({idx}/{total}): **{po_num}** → `{target_date}`")
                    try:
                        process_single_po(page, po_num, target_date)
                        updated_count += 1
                        results.append({"PO Number": po_num, "Input Date": raw_date, "Dynamics Date": target_date, "Status": "Updated"})
                    except Exception as err:
                        failed_count += 1
                        results.append({"PO Number": po_num, "Input Date": raw_date, "Dynamics Date": target_date, "Status": f"Failed: {str(err).splitlines()[0]}"})
                        recover_to_search_page(page)

                m_updated.metric("Updated", updated_count)
                m_failed.metric("Failed", failed_count)
                m_processed.metric("Processed", f"{idx} / {total}")

                table_placeholder.dataframe(pd.DataFrame(results), use_container_width=True)
                progress_bar.progress(idx / total)

            browser.close()
            status_box.success(f"Batch finished! {updated_count} updated, {failed_count} failed.")
    except Exception as conn_err:
        st.error(f"Connection Error: {conn_err}")