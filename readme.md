
# Mhj Portal Date Replacer

A simple Streamlit and Playwright automation tool that bulk-updates **Ex. factory dates** on confirmed open Purchase Orders (POs) inside the **Microsoft Dynamics 365 Vendor Portal**.

Instead of manually opening each PO, updating the date, and accepting changes one by one, you can paste a list of PO numbers and dates directly from Excel and let the app process them automatically inside your logged-in Chrome browser.

---

## Overall Purpose

- **Eliminate repetitive manual entry:** Automate updating `Ex. factory date` (`DXC_ExShipDate`) across dozens of Purchase Orders in Dynamics 365.
- **Stay authenticated safely:** Connects to a dedicated Chrome session via Chrome DevTools Protocol (`port 9222`), so you log in normally once and the script reuses your active session.
- **Track progress in real time:** Displays a live progress bar, `Updated` / `Failed` / `Processed` counters, and a results table directly in the browser.
- **Graceful error recovery:** If a single PO fails midway, the script tries to close popups/panels and return to the main PO list so the rest of the batch can continue.

---

## Flow of Information

```text
[Excel / Clipboard]
        │  Paste 2 columns: PO Number + Date (MM/DD/YYYY)
        ▼
[Streamlit UI (app.py)]
        │  1. Parses tab, comma, or space-separated rows
        │  2. Normalizes hyphens (-) to slashes (/)
        │  3. Validates date format (MM/DD/YYYY)
        ▼
[Playwright over CDP ([http://127.0.0.1:9222](http://127.0.0.1:9222))]
        │  Finds open tab matching "PurchVendorPortalConfirmedOpenOrders"
        ▼
[Dynamics 365 Vendor Portal — For each valid PO]
        │  1. Search PO in left filter bar & select it
        │  2. Click "Suggest changes"
        │  3. Wait for "Purchase order response" page
        │  4. Enter new date in "Ex. factory date" field
        │  5. Click "Yes" on line-update confirmation popup
        │  6. Click "Accept with changes" (checks "..." overflow if narrow)
        │  7. Click "OK" on the slide-out panel (+ any extra "Yes" popup)
        │  8. Wait to return to "Open confirmed purchase orders"
        │     (On error → recover_to_search_page() resets the screen)
        ▼
[Live Results Dashboard in Streamlit]
        └─ Updates counters, progress bar, and status table after each PO

```

---

## Project Structure

```text
.
├── app.py              # Main Streamlit UI and Playwright automation logic
├── launch_chrome.bat   # Opens Chrome with remote debugging (port 9222) & dedicated profile
├── run_app.bat         # Starts the Streamlit app using the bundled python_env
└── chrome_profile/     # Created automatically to store your Chrome session/login

```

*(Rename `launch_chrome.bat` / `run_app.bat` above if your `.bat` files use different names.)*

---

## Prerequisites

* **Windows** with **Google Chrome** installed (in either `C:\Program Files\Google\Chrome\Application\` or `C:\Program Files (x86)\Google\Chrome\Application\`).
* **Python environment** (either the included `python_env` folder or your own Python installation) with:
* `streamlit`
* `pandas`
* `playwright`



If you are running outside the bundled `python_env`, install dependencies with:

```bash
pip install streamlit pandas playwright

```

*(Because this script attaches to an already-installed Chrome browser via CDP, you do not need to download separate Playwright browser binaries.)*

---

## How to Use

### Step 1: Launch Chrome with Remote Debugging

1. Double-click **`launch_chrome.bat`**.
2. A Chrome window will open directly to the Dynamics 365 Vendor Portal (`PurchVendorPortalConfirmedOpenOrders`) using a separate profile folder (`chrome_profile`).
3. **Log in** to Dynamics 365 and make sure the **Open confirmed purchase orders** page is fully loaded.
4. Keep this Chrome window open while the automation runs.

### Step 2: Start the Automation App

1. Double-click **`run_app.bat`** (or run `streamlit run app.py` from your terminal).
2. The **Dynamics 365 — Ex. Factory Date Updater** interface will open in your browser.

### Step 3: Paste Your POs and Dates

Copy two columns directly from Excel and paste them into the text box. Dates must be in **`MM/DD/YYYY`** format (hyphens like `12-17-2026` are automatically converted to `12/17/2026`).

Supported separators: **Tab** (default from Excel), **Comma**, or **Space**.

Example input:

```text
PO478725	12/17/2026
PO478818	12-20-2026
PO478901, 01/05/2027

```

### Step 4: Run and Monitor

1. Click **Start Automation**.
2. Do not interact with the Dynamics 365 Chrome tab while it is running so clicks and keystrokes stay in sync.
3. Watch the live **Updated**, **Failed**, and **Processed** counters, progress bar, and status table until the batch finishes.

---

## Input Validation & Statuses

| Status | Meaning |
| --- | --- |
| `Ready` | Row parsed successfully and date is valid `MM/DD/YYYY`. |
| `Invalid row (need PO and Date)` | Line had fewer than 2 values. |
| `Invalid date (use MM/DD/YYYY): ...` | Date could not be parsed as `MM/DD/YYYY`. |
| `Updated` | PO date was changed and accepted in Dynamics 365. |
| `Failed: <reason>` | Something timed out or failed; check the message and retry that PO. |

---

## Troubleshooting

* **`Connection Error` / `Dynamics 365 tab not found**`
* Make sure you opened Chrome using `launch_chrome.bat` (which sets `--remote-debugging-port=9222`) rather than a normal Chrome window.
* Confirm that the open tab URL still contains `PurchVendorPortalConfirmedOpenOrders`.


* **`Could not locate the left 'Filter' input box`**
* Ensure the Dynamics 365 page is fully loaded, zoomed at a normal scale (e.g., 100%), and showing the **Open confirmed purchase orders** list view.


* **`Accept with changes` button not found**
* The script automatically checks the `...` overflow menu if the browser window is narrow, but maximizing the Chrome window gives the most reliable results.


* **Session logged out or slow network**
* Refresh the Dynamics 365 tab, log back in, and re-run only the POs marked `Failed`.



