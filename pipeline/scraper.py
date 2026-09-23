from dataclasses import asdict
from datetime import datetime
import json
import logging
from pathlib import Path
import time
from typing import List, Optional

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    StaleElementReferenceException,
    ElementNotInteractableException,
    JavascriptException,
    WebDriverException,
)

from parsers import (
    count_rendered_sections,
    count_reported_sections,
    TimeSlot,
    Location,
    Section,
    Course,
    Subject,
    parse_days,
    parse_time,
    parse_location,
    parse_dates,
    scrape_search_results,
)

logger = logging.getLogger(__name__)


SUBJECT_CODES = [
    'ACG', 'ADE', 'ADV', 'AFA', 'AFH', 'AFR', 'AMH', 'AML', 'ANG', 'ANT', 'APK',
    'ARA', 'ARC', 'ARE', 'ARH', 'ART', 'ASH', 'ASL', 'AST', 'ATR', 'AVM', 'BCH',
    'BME', 'BMS', 'BOT', 'BSC', 'BTE', 'BUL', 'CAI', 'CAP', 'CBH', 'CCE', 'CCJ',
    'CDA', 'CEG', 'CEN', 'CES', 'CGN', 'CGS', 'CHI', 'CHM', 'CHS', 'CIS', 'CJC',
    'CJE', 'CJJ', 'CJL', 'CJT', 'CLA', 'CLP', 'CLT', 'CNT', 'COM', 'COP', 'COT',
    'CPO', 'CRW', 'CWR', 'CYP', 'DAA', 'DAE', 'DAN', 'DEP', 'DIE', 'DIG', 'DSC',
    'EAB', 'EAP', 'EAS', 'EBD', 'ECM', 'ECO', 'ECP', 'ECS', 'ECT', 'ECW', 'EDA',
    'EDE', 'EDF', 'EDG', 'EDH', 'EDM', 'EDP', 'EDS', 'EEC', 'EEE', 'EEL', 'EES',
    'EEX', 'EGC', 'EGI', 'EGM', 'EGN', 'EGS', 'EIN', 'ELD', 'EMA', 'EME', 'EML',
    'EMR', 'ENC', 'ENG', 'ENL', 'ENT', 'ENV', 'ENY', 'ESE', 'ESI', 'EUH', 'EVR',
    'EXP', 'FIL', 'FIN', 'FLE', 'FOL', 'FRE', 'FRT', 'FRW', 'FSS', 'GEA', 'GEB',
    'GEO', 'GER', 'GEW', 'GEY', 'GIS', 'GLY', 'GMS', 'GRA', 'HAI', 'HAT', 'HBR',
    'HCW', 'HFT', 'HIM', 'HIS', 'HLP', 'HMG', 'HSA', 'HSC', 'HUM', 'HUN', 'IDC',
    'IDH', 'IDS', 'IHS', 'INP', 'INR', 'ISC', 'ISM', 'ITA', 'ITT', 'ITW', 'JOU',
    'JPN', 'JST', 'KOR', 'LAE', 'LAH', 'LAS', 'LDR', 'LEI', 'LIN', 'LIT', 'MAA',
    'MAC', 'MAD', 'MAE', 'MAN', 'MAP', 'MAR', 'MAS', 'MAT', 'MCB', 'MDC', 'MDE',
    'MDI', 'MDR', 'MDX', 'MET', 'MGF', 'MHF', 'MHS', 'MLS', 'MMC', 'MSL', 'MTG',
    'MUC', 'MUE', 'MUG', 'MUH', 'MUL', 'MUM', 'MUN', 'MUO', 'MUS', 'MUT', 'MVB',
    'MVJ', 'MVK', 'MVO', 'MVP', 'MVS', 'MVV', 'MVW', 'NGR', 'NSP', 'NUR', 'OCE',
    'OSE', 'PAD', 'PAF', 'PAZ', 'PCB', 'PCO', 'PEL', 'PEM', 'PEO', 'PET', 'PGY',
    'PHC', 'PHH', 'PHI', 'PHM', 'PHP', 'PHT', 'PHY', 'PHZ', 'PLA', 'POR', 'POS',
    'POT', 'PPE', 'PSB', 'PSC', 'PSY', 'PUP', 'PUR', 'QMB', 'RED', 'REE', 'REL',
    'RMI', 'RTV', 'RUS', 'RUT', 'SCC', 'SCE', 'SDS', 'SLS', 'SOP', 'SOW', 'SPA',
    'SPB', 'SPC', 'SPM', 'SPN', 'SPS', 'SPT', 'SPW', 'SSE', 'STA', 'SYA', 'SYD',
    'SYG', 'SYO', 'SYP', 'TAX', 'THE', 'TPA', 'TPP', 'TSL', 'TTE', 'URP', 'VIC',
    'WOH', 'WST', 'ZOO'
]

BASE_URL = "https://csprod-ss.net.ucf.edu/psc/CSPROD/EMPLOYEE/SA/c/COMMUNITY_ACCESS.CLASS_SEARCH.GBL"

TERM_LABELS = {
    'SP26': 'Spring 2026',
    'SU26': 'Summer 2026',
    'FA26': 'Fall 2026',
    'SP25': 'Spring 2025',
    'SU25': 'Summer 2025',
    'FA25': 'Fall 2025',
}

TERM_TO_STRM = {
    'SP25': '1830', 'SU25': '1840', 'FA25': '1850',
    'SP26': '1860', 'SU26': '1870', 'FA26': '1880',
    'SP27': '1890',
}


def setup_driver(headless: bool = True) -> webdriver.Chrome:
    """Initialize Chrome WebDriver with options."""
    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")

    driver = webdriver.Chrome(options=options)
    driver.implicitly_wait(10)
    return driver


def wait_for_page_load(driver: webdriver.Chrome, timeout: int = 30):
    """Wait for page to finish loading."""
    WebDriverWait(driver, timeout).until(
        lambda d: d.execute_script("return document.readyState") == "complete"
    )
    time.sleep(0.3)


def select_term(driver: webdriver.Chrome, term_code: str) -> None:
    """Select the correct term from PeopleSoft's term dropdown.

    The dropdown element is CLASS_SRCH_WRK2_STRM$35$. If the desired term
    is already selected, this is a no-op. Otherwise, selects by STRM value
    and waits for the AJAX refresh.
    """
    strm = TERM_TO_STRM.get(term_code)
    if strm is None:
        raise ValueError(
            f"Unknown term code '{term_code}'. "
            f"Known codes: {', '.join(sorted(TERM_TO_STRM))}"
        )

    try:
        term_dropdown = Select(
            driver.find_element(By.ID, "CLASS_SRCH_WRK2_STRM$35$")
        )
        current = term_dropdown.first_selected_option.get_attribute("value")
        if current == strm:
            return

        term_dropdown.select_by_value(strm)
        logger.info("Selected term: %s (STRM %s)", term_code, strm)

        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located(
                (By.ID, "CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH")
            )
        )
        time.sleep(0.5)
    except (NoSuchElementException, TimeoutException) as e:
        logger.error("Failed to select term %s: %s", term_code, e)
        raise


# A single blank-career ("") pass returns ALL careers (UGRD + GRAD + MED + OTHR)
# in one search, verified manually against UCF PeopleSoft with COP (223 sections,
# including COP 5xxx/6xxx/7xxx grad courses). The blank option MUST be selected
# LAST, after every other field, because PeopleSoft's onchange AJAX re-renders
# the form and reverts the career dropdown to its UGRD default on subsequent
# changes to location / open-only.
CAREER_LEVELS = [""]


def dismiss_overflow_confirmation(driver: webdriver.Chrome, subject_code: str, timeout: int = 8) -> bool:
    """Click OK on the ">300 classes, continue?" modal if PeopleSoft shows it.

    Returns True if the modal was found and dismissed, False otherwise. The
    modal takes a few seconds to appear after clicking Search, but is not
    guaranteed to appear at all (most subjects stay under the 300-class cap).
    We poll briefly; if no modal appears we assume this subject is under the
    cap and let the caller's results-wait do its job.
    """
    end = time.time() + timeout
    while time.time() < end:
        frames = driver.find_elements(By.ID, "ptModFrame_0")
        if frames and frames[0].is_displayed():
            try:
                driver.switch_to.frame(frames[0])
                # The OK button id literally contains a '#' prefix, which is
                # invalid in CSS selectors -- use XPath with the exact id.
                ok_buttons = driver.find_elements(By.XPATH, "//input[@id='#ICSave']")
                if ok_buttons and ok_buttons[0].is_displayed():
                    driver.execute_script("arguments[0].click();", ok_buttons[0])
                    logger.info(
                        "Dismissed '>300 classes' confirmation for %s",
                        subject_code,
                    )
                    driver.switch_to.default_content()
                    return True
            except (NoSuchElementException, StaleElementReferenceException) as e:
                logger.debug("Modal dismiss attempt failed: %s", e)
            finally:
                try:
                    driver.switch_to.default_content()
                except WebDriverException:
                    pass
        time.sleep(0.3)
    return False


OPEN_ONLY_CHECKBOX_ID = "SSR_CLSRCH_WRK_SSR_OPEN_ONLY$6"
OPEN_ONLY_HIDDEN_ID = "SSR_CLSRCH_WRK_SSR_OPEN_ONLY$chk$6"

# PeopleSoft reads the hidden companion field, not the checkbox. The checkbox
# renders unchecked with the hidden field blank, and a blank is treated as
# "open classes only" -- so a scrape that merely observes the checkbox as
# unselected still silently drops every full section. Only the checkbox's
# onclick writes 'N', and clicking is unreliable here (a double toggle leaves
# the search returning nothing), so set both directly.
_DISABLE_OPEN_ONLY_JS = """
var cb = document.getElementById(arguments[0]);
var hidden = document.getElementById(arguments[1]);
if (cb) { cb.checked = false; }
if (!hidden) { return 'no-hidden-field'; }
hidden.value = 'N';
return hidden.value;
"""


def disable_open_only(driver: webdriver.Chrome) -> bool:
    """Turn off the "Show Open Classes Only" filter. Returns True on success."""
    try:
        result = driver.execute_script(
            _DISABLE_OPEN_ONLY_JS, OPEN_ONLY_CHECKBOX_ID, OPEN_ONLY_HIDDEN_ID
        )
    except JavascriptException as e:
        logger.warning("Could not disable 'Show Open Classes Only': %s", e)
        return False
    if result != "N":
        logger.warning("'Show Open Classes Only' opt-out did not stick: %s", result)
        return False
    return True


CATALOG_NBR_ID = "SSR_CLSRCH_WRK_CATALOG_NBR$1"
CATALOG_OP_ID = "SSR_CLSRCH_WRK_SSR_EXACT_MATCH1$1"

# PeopleSoft's catalog-number operator offers no "between", so a range is
# expressed as one bound per search: 'T' (<=) and 'G' (>=). Splitting a
# subject at the upper/lower division boundary keeps each half under the
# 300-class cap for every subject observed so far.
CATALOG_SPLITS = [("T", "2999"), ("G", "3000")]


# These fields live in PeopleSoft's collapsed "Additional Search Criteria"
# panel, so they are present in the DOM but not interactable -- native
# send_keys raises "element not interactable", which surfaces as a driver
# crash and loses the subject. Assign the values and dispatch change so the
# page's own onchange (addchg_win0) still registers the edit.
_APPLY_CATALOG_JS = """
var op = document.getElementById(arguments[0]);
var nbr = document.getElementById(arguments[1]);
if (!op || !nbr) { return 'missing-field'; }
op.value = arguments[2];
op.dispatchEvent(new Event('change', {bubbles: true}));
nbr.value = arguments[3];
nbr.dispatchEvent(new Event('change', {bubbles: true}));
return op.value + '|' + nbr.value;
"""


def apply_catalog_filter(driver: webdriver.Chrome, operator: str, number: str) -> bool:
    """Restrict the search to a catalog-number range. Returns True on success."""
    try:
        result = driver.execute_script(
            _APPLY_CATALOG_JS, CATALOG_OP_ID, CATALOG_NBR_ID, operator, number,
        )
    except JavascriptException as e:
        logger.warning("Could not apply catalog filter %s %s: %s", operator, number, e)
        return False
    if result != f"{operator}|{number}":
        logger.warning(
            "Catalog filter %s %s did not stick: %s", operator, number, result,
        )
        return False
    logger.info("Restricted catalog number: %s %s", operator, number)
    return True


LOCATION_DROPDOWN_ID = "SSR_CLSRCH_WRK_LOCATION$4"


def select_main_campus(driver: webdriver.Chrome, attempts: int = 3) -> bool:
    """Set the campus filter to Main Campus, retrying within the page.

    Choosing the location fires an AJAX re-render that routinely staled the
    element mid-selection, leaving the filter unset. Re-finding the dropdown
    and trying again is far cheaper -- and far more reliable -- than failing
    the search and re-navigating from scratch.
    """
    for attempt in range(attempts):
        try:
            dropdown = Select(driver.find_element(By.ID, LOCATION_DROPDOWN_ID))
            for option in dropdown.options:
                if "Main" in option.text or "Orlando" in option.text:
                    dropdown.select_by_visible_text(option.text)
                    break
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, OPEN_ONLY_CHECKBOX_ID))
            )
            time.sleep(0.3)  # AJAX settle
        except (NoSuchElementException, StaleElementReferenceException,
                TimeoutException) as e:
            logger.debug("Location selection attempt %d failed: %s", attempt + 1, e)
        if verify_main_campus(driver):
            if attempt:
                logger.info("Campus filter set on attempt %d", attempt + 1)
            return True
        time.sleep(0.5)
    return False


def verify_main_campus(driver: webdriver.Chrome) -> bool:
    """Confirm the campus filter survived PeopleSoft's form re-renders.

    Selecting the location goes stale often, and the failure is silent: the
    search then covers every campus. That is how FA26 picked up Downtown
    rooms (CMB, OTC5) for DIG, which do not belong on a main-campus map.
    """
    try:
        selected = Select(
            driver.find_element(By.ID, LOCATION_DROPDOWN_ID)
        ).first_selected_option.text
    except (NoSuchElementException, StaleElementReferenceException) as e:
        logger.warning("Could not read location dropdown: %s", e)
        return False
    if "Main" not in selected and "Orlando" not in selected:
        logger.warning("Campus filter not applied (selected %r)", selected)
        return False
    return True


def search_subject(driver: webdriver.Chrome, subject_code: str, career: str = "",
                   debug: bool = False, term_code: str = "SP26",
                   catalog: Optional[tuple] = None) -> str:
    """
    Execute search for a specific subject and return the results HTML.

    Field-interaction order mirrors the user's verified manual click sequence
    and MUST NOT be reordered casually:
    1. Navigate fresh to the search page
    2. Enter subject code
    3. Tick "Verify Search"
    4. Select "Main Campus (Orlando)" for Location
    5. Untick "Show Open Classes Only"
    6. Select Course Career (blank = all careers) -- LAST, no field touched after
    7. Re-untick "Show Open Classes Only" (the career AJAX resets it)
    8. Click Search and wait for results
    """
    debug_dir = Path(__file__).parent / "debug"
    
    try:
        # Clear cookies before each subject. PeopleSoft holds server-side
        # session state that survives `driver.get(BASE_URL)` and leaves the
        # form in a half-stale state for the second-and-subsequent subject in
        # a session, causing the search to time out or return empty results.
        # delete_all_cookies forces a clean PeopleSoft session per subject.
        try:
            driver.delete_all_cookies()
        except WebDriverException as cookie_err:
            logger.debug("delete_all_cookies failed (continuing): %s", cookie_err)

        # Always navigate fresh to the search page. The "Modify Search" path
        # has proved unreliable: for subjects with no results, the modify-search
        # page transition hangs and times out. Fresh navigation is ~2s slower
        # but 100% reliable.
        driver.get(BASE_URL)
        wait_for_page_load(driver)

        # Debug: Save initial page state
        if debug:
            debug_dir.mkdir(exist_ok=True)
            driver.save_screenshot(str(debug_dir / f"{subject_code}_initial.png"))
            with open(debug_dir / f"{subject_code}_initial.html", "w", encoding="utf-8") as f:
                f.write(driver.page_source)
            logger.debug("Debug files saved to %s", debug_dir)

        # Wait for search form to be interactive
        WebDriverWait(driver, 15).until(
            EC.element_to_be_clickable((By.ID, "CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH"))
        )
        time.sleep(0.5)  # PeopleSoft JS initialization buffer

        # 0. Select term FIRST, before any other field interaction
        select_term(driver, term_code)

        # Find elements with correct UCF PeopleSoft IDs
        try:
            search_button = driver.find_element(By.ID, "CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH")
        except NoSuchElementException:
            logger.error("Could not find search button!")
            return ""

        # 1. Enter subject code
        try:
            subject_field = driver.find_element(By.ID, "SSR_CLSRCH_WRK_SUBJECT$0")
            subject_field.clear()
            subject_field.send_keys(subject_code)
            logger.info("Entered subject: %s", subject_code)
        except NoSuchElementException:
            logger.error("Could not find subject field!")
            return ""

        # 1b. Narrow by catalog number when the caller is splitting an
        # overflowing subject. Neither of these fields posts the form (only
        # the career dropdown does), so they are safe to set here.
        if catalog:
            apply_catalog_filter(driver, catalog[0], catalog[1])

        # 2. Tick "Verify Search" checkbox
        try:
            verify_checkbox = driver.find_element(By.ID, "FX_CLSSRCH_DER_FLAG")
            if not verify_checkbox.is_selected():
                verify_checkbox.click()
                logger.info("Checked verify search")
        except NoSuchElementException:
            logger.warning("Verify checkbox not found (continuing anyway)")

        time.sleep(0.2)  # PeopleSoft checkbox AJAX buffer

        # 3. Select Location - Main Campus (Orlando)
        if not select_main_campus(driver):
            logger.warning("Campus filter would not stick for %s", subject_code)
            return ""

        # 4. Untick "Show Open Classes Only". Re-applied after the career
        # dropdown below, because that AJAX re-render resets it.
        disable_open_only(driver)

        # 5. Set Course Career LAST, so no subsequent AJAX re-renders it.
        # PeopleSoft reverts the dropdown to UGRD on every form refresh, so
        # this MUST come after every other field has been set. Only click the
        # dropdown if the desired value differs from current; re-selecting the
        # same value does not fire onchange and leaves form state stale.
        try:
            career_dropdown = Select(driver.find_element(By.ID, "SSR_CLSRCH_WRK_ACAD_CAREER$3"))
            current_career = career_dropdown.first_selected_option.get_attribute("value")
            if current_career != career:
                career_dropdown.select_by_value(career)
                logger.info("Set career to: %s (was %s)", career or "blank", current_career or "blank")
                # Wait for PeopleSoft AJAX refresh, then verify selection stuck
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.ID, "SSR_CLSRCH_WRK_ACAD_CAREER$3"))
                )
                time.sleep(0.3)
                post_career = Select(
                    driver.find_element(By.ID, "SSR_CLSRCH_WRK_ACAD_CAREER$3")
                ).first_selected_option.get_attribute("value")
                if post_career != career:
                    logger.warning(
                        "Career dropdown reverted to %s after setting %s",
                        post_career or "blank", career or "blank",
                    )
            else:
                logger.info("Career already %s, skipping re-selection", career or "blank")
        except (NoSuchElementException, StaleElementReferenceException, TimeoutException) as e:
            logger.warning("Career dropdown issue: %s", e)

        # Debug: Save state before search
        if debug:
            driver.save_screenshot(str(debug_dir / f"{subject_code}_before_search.png"))

        # 6. Re-apply the open-only opt-out. Selecting the career above
        # re-renders the form and restores PeopleSoft's default, so this must
        # be the last thing touched before the search is submitted.
        disable_open_only(driver)

        # 7. Click Search button
        driver.execute_script("arguments[0].click();", search_button)
        logger.info("Clicked search...")

        # Dismiss PeopleSoft's "Your search will return over 300 classes,
        # would you like to continue?" confirmation modal if it appears. The
        # modal is an iframe (`ptModFrame_0`) containing an OK button with
        # id `#ICSave`. Without clicking OK, the search stalls indefinitely
        # and the results wait times out -- which was the root cause of
        # EEL/PHY/OCE "overflow" being silently dropped.
        dismiss_overflow_confirmation(driver, subject_code)

        # Wait for results page to load - look for EITHER results OR no-results message
        try:
            WebDriverWait(driver, RESULTS_WAIT_TIMEOUT).until(
                lambda d: (
                    d.find_elements(By.XPATH, "//*[contains(text(), 'class section')]")
                    or d.find_elements(By.ID, "DERIVED_CLSMSG_ERROR_TEXT")
                )
            )
        except TimeoutException:
            if debug:
                driver.save_screenshot(str(debug_dir / f"{subject_code}_no_results.png"))
                with open(debug_dir / f"{subject_code}_no_results.html", "w", encoding="utf-8") as f:
                    f.write(driver.page_source)
            # The results wait times out for two unrelated reasons: a huge
            # department (EEL, PHY, OCE) whose cap-exceeded message never
            # finishes rendering, and an ordinary slow page. They are
            # indistinguishable here, so report TIMEOUT and let
            # _search_single_career_with_retry retry. Only once every retry
            # has timed out does it conclude overflow and split the careers.
            logger.warning("Timeout waiting for results for %s", subject_code)
            return TIMEOUT_SENTINEL

        # Check if we got an error message. PeopleSoft uses the same element
        # for both "no results" and "too many results (narrow your search)",
        # so we must read the text to tell them apart.
        error_elements = driver.find_elements(By.ID, "DERIVED_CLSMSG_ERROR_TEXT")
        if error_elements:
            err_text = (error_elements[0].text or "").strip().lower()
            if "narrow" in err_text or "additional selection" in err_text:
                logger.info("Too many results for %s (overflow, will retry with career split)", subject_code)
                return OVERFLOW_SENTINEL
            logger.info("No classes found for %s", subject_code)
            return NO_RESULTS_SENTINEL

        logger.info("Results loaded!")

        wait_for_page_load(driver)

        # Expand all course sections to see section details
        expand_all_sections(driver)

        page_source = driver.page_source

        # Debug: Save final state
        if debug:
            driver.save_screenshot(str(debug_dir / f"{subject_code}_results.png"))
            with open(debug_dir / f"{subject_code}_results.html", "w", encoding="utf-8") as f:
                f.write(page_source)

        # Trust the page only when it rendered everything it says it found.
        # A short page is either a silent truncation of an oversized result
        # set or a half-rendered one; both are answered by narrowing the
        # search, and both are invisible without this check.
        reported = count_reported_sections(page_source)
        rendered = count_rendered_sections(page_source)
        if reported is not None and rendered < reported:
            logger.warning(
                "Partial results for %s: page reports %d sections, rendered %d",
                subject_code, reported, rendered,
            )
            return OVERFLOW_SENTINEL

        return page_source

    except TimeoutException as e:
        logger.error("Timeout while searching for %s: %s", subject_code, e)
        if debug:
            debug_dir.mkdir(exist_ok=True)
            driver.save_screenshot(str(debug_dir / f"{subject_code}_timeout.png"))
            with open(debug_dir / f"{subject_code}_timeout.html", "w", encoding="utf-8") as f:
                f.write(driver.page_source)
        return ""
    except WebDriverException:
        # Let driver crashes (invalid session id, etc.) propagate to the outer
        # loop so it can restart the browser. Swallowing these causes every
        # subsequent subject in the run to silently fail against a dead driver.
        raise
    except Exception as e:
        logger.error("Error searching for %s: %s", subject_code, e)
        if debug:
            debug_dir.mkdir(exist_ok=True)
            try:
                driver.save_screenshot(str(debug_dir / f"{subject_code}_error.png"))
                with open(debug_dir / f"{subject_code}_error.html", "w", encoding="utf-8") as f:
                    f.write(driver.page_source)
            except Exception as screenshot_err:
                logger.debug("Failed to save debug screenshot: %s", screenshot_err)
        return ""


def expand_all_sections(driver: webdriver.Chrome):
    """Expand all collapsible course sections to reveal section details."""
    try:
        expand_links = driver.find_elements(
            By.CSS_SELECTOR,
            "a[id^='CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH']"
        )

        # Batch-click all expand links, then wait once for page to settle
        for link in expand_links:
            try:
                if link.is_displayed():
                    driver.execute_script("arguments[0].click();", link)
            except (StaleElementReferenceException, ElementNotInteractableException, JavascriptException) as expand_err:
                logger.debug("Failed to expand section link: %s", expand_err)
                continue

        if expand_links:
            wait_for_page_load(driver)
    except Exception as e:
        logger.error("Error expanding sections: %s", e)


def save_data(subjects: List[Subject], term_code: str = "SP26", output_path: Optional[Path] = None):
    """Save scraped data to JSON file.

    Args:
        subjects: Scraped subject data
        term_code: Term code (used for default output filename)
        output_path: Optional custom output path. If None, uses
                     archive/courses_{term_code}.json (default behavior).
    """
    data_dir = Path(__file__).parent / "archive"
    data_dir.mkdir(exist_ok=True)

    term_label = TERM_LABELS.get(term_code, term_code)

    data = {
        "last_updated": datetime.now().isoformat(),
        "term": term_label,
        "subjects": [asdict(subject) for subject in subjects]
    }

    if output_path is None:
        output_path = data_dir / f"courses_{term_code}.json"
    with open(output_path, "w") as f:
        json.dump(data, f, indent=2)

    logger.info("Data saved to %s", output_path)


MAX_RETRIES = 3
RETRY_BASE_DELAY = 2.0

# A results-wait timeout costs RESULTS_WAIT_TIMEOUT seconds, so retry it
# far less eagerly than a cheap failure before concluding overflow.
TIMEOUT_MAX_RETRIES = 1

# Career levels to try when a blank-career search exceeds the class cap.
SPLIT_CAREERS = ["UGRD", "GRAD", "MED", "OTHR"]

# Restart the browser every N subjects to prevent chromedriver memory/state
# accumulation that causes crashes on long scraping runs.
BROWSER_RESTART_INTERVAL = 40

# Sentinel returned by search_subject when the search executed successfully
# but PeopleSoft reported no matching classes (a legitimate empty result).
NO_RESULTS_SENTINEL = "__NO_RESULTS__"

# Sentinel returned when PeopleSoft's result set exceeds its cap and the UI
# asks us to narrow the search ("Specify additional selection criteria..."),
# or when the results wait times out on a huge department (which empirically
# correlates with overflow). Caller must retry with narrower criteria --
# scrape_subject_with_retry handles this by splitting a blank-career search
# into explicit UGRD + GRAD passes.
OVERFLOW_SENTINEL = "__OVERFLOW__"

# Sentinel returned when the results wait expired without the page rendering
# either results or an error message. Unlike OVERFLOW this is retryable: a
# slow page often loads fine on the next attempt, and treating it as overflow
# sent small subjects (ACG, ARH, BCH) down the lossy career-split path.
TIMEOUT_SENTINEL = "__TIMEOUT__"

# Seconds to wait for a search's results (or error message) to render.
RESULTS_WAIT_TIMEOUT = 90


def _checkpoint_path(term_code: str) -> Path:
    return Path(__file__).parent / "archive" / f"checkpoint_{term_code}.json"


def load_checkpoint(term_code: str) -> dict:
    """Load checkpoint data for resumable scraping. Returns empty dict if none exists."""
    cp_path = _checkpoint_path(term_code)
    if cp_path.exists():
        with open(cp_path, "r") as f:
            return json.load(f)
    return {}


def save_checkpoint(term_code: str, completed: List[str], failed: List[str]):
    """Save checkpoint with completed/failed subject lists."""
    cp_path = _checkpoint_path(term_code)
    cp_path.parent.mkdir(exist_ok=True)
    data = {
        "term": term_code,
        "completed_subjects": completed,
        "failed_subjects": failed,
        "timestamp": datetime.now().isoformat(),
    }
    with open(cp_path, "w") as f:
        json.dump(data, f, indent=2)


def delete_checkpoint(term_code: str):
    """Remove checkpoint file after successful completion."""
    cp_path = _checkpoint_path(term_code)
    if cp_path.exists():
        cp_path.unlink()
        logger.info("Checkpoint file removed: %s", cp_path)


def _search_single_career_with_retry(
    driver: webdriver.Chrome,
    code: str,
    career: str,
    debug: bool,
    term_code: str = "SP26",
    catalog: Optional[tuple] = None,
) -> str:
    """Search one career (optionally one catalog range) with backoff on failure."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            html_content = search_subject(
                driver, code, career=career, debug=debug,
                term_code=term_code, catalog=catalog,
            )
        except WebDriverException:
            raise  # Let caller handle driver crashes
        if html_content == NO_RESULTS_SENTINEL:
            return NO_RESULTS_SENTINEL
        if html_content == OVERFLOW_SENTINEL:
            # Don't retry overflow -- the result set won't shrink on its own.
            # Let the caller decide whether to narrow the search.
            return OVERFLOW_SENTINEL
        if html_content == TIMEOUT_SENTINEL:
            # A page too large to render times out instead of reporting the
            # cap. Retrying that costs a minute and a half each time, so give
            # it one extra attempt and then let the caller narrow the search.
            if attempt >= TIMEOUT_MAX_RETRIES:
                logger.warning(
                    "%s [%s] timed out on %d attempts, treating as overflow",
                    code, career or "blank", attempt + 1,
                )
                return OVERFLOW_SENTINEL
        elif html_content:
            return html_content
        if attempt < MAX_RETRIES:
            delay = RETRY_BASE_DELAY * (2 ** attempt)
            logger.warning(
                "Attempt %d/%d failed for %s [%s], retrying in %.1fs",
                attempt + 1, MAX_RETRIES, code, career, delay,
            )
            time.sleep(delay)
    return ""


def _section_key(section: Section) -> tuple:
    """Identity of a meeting pattern, for deduping across search buckets."""
    time_slot = section.time
    location = section.location
    return (
        tuple(section.days or ()),
        (time_slot.start, time_slot.end) if time_slot else None,
        (location.building, location.room) if location else None,
        section.start_date,
        section.end_date,
    )


def _merge_courses(all_courses: dict, courses: list) -> None:
    """Merge parsed courses into the accumulator, deduping by course number."""
    for course in courses:
        existing = all_courses.get(course.number)
        if existing is None:
            all_courses[course.number] = course
            continue
        # The same course can appear in more than one bucket (a catalog split
        # boundary, or a course offered at two career levels). Keep the union
        # of meeting patterns without duplicating the shared ones.
        seen = {_section_key(s) for s in existing.sections}
        for section in course.sections:
            key = _section_key(section)
            if key not in seen:
                seen.add(key)
                existing.sections.append(section)


def _scrape_career(
    driver: webdriver.Chrome,
    code: str,
    career: str,
    debug: bool,
    term_code: str,
    all_courses: dict,
    allow_catalog_split: bool = True,
) -> str:
    """Scrape one career level, splitting by catalog number if it overflows.

    Career is the cleaner partition, so the blank-career pass sets
    allow_catalog_split=False and reports "overflow" to let the caller split
    by career first. Catalog ranges then narrow whichever career is still
    over the cap.

    Returns "ok" (results or a legitimate empty), "overflow", or "failed".
    """
    career_label = career or "blank"
    result = _search_single_career_with_retry(
        driver, code, career, debug, term_code=term_code,
    )
    if result == NO_RESULTS_SENTINEL:
        logger.info("  [%s %s] No results", code, career_label)
        return "ok"
    if result and result != OVERFLOW_SENTINEL:
        courses = scrape_search_results(result)
        _merge_courses(all_courses, courses)
        logger.info("  [%s %s] %d courses parsed", code, career_label, len(courses))
        return "ok"
    if not result:
        logger.warning("  [%s %s] Failed after %d retries", code, career_label, MAX_RETRIES)
        return "failed"
    if not allow_catalog_split:
        logger.info("  [%s %s] Overflow", code, career_label)
        return "overflow"

    # Overflow: narrow to catalog-number ranges and take the union. A bucket
    # that still overflows is logged and skipped rather than discarding the
    # buckets that did succeed -- partial data beats dropping the subject.
    logger.info("  [%s %s] Overflow, splitting by catalog number", code, career_label)
    succeeded = False
    for operator, number in CATALOG_SPLITS:
        bucket = _search_single_career_with_retry(
            driver, code, career, debug, term_code=term_code,
            catalog=(operator, number),
        )
        label = f"{code} {career_label} {operator}{number}"
        if bucket == NO_RESULTS_SENTINEL:
            logger.info("  [%s] No results", label)
            succeeded = True
        elif bucket == OVERFLOW_SENTINEL:
            logger.warning("  [%s] Still overflows; data for this range is incomplete", label)
        elif bucket:
            courses = scrape_search_results(bucket)
            _merge_courses(all_courses, courses)
            logger.info("  [%s] %d courses parsed", label, len(courses))
            succeeded = True
        else:
            logger.warning("  [%s] Failed after %d retries", label, MAX_RETRIES)
    return "ok" if succeeded else "overflow"


def scrape_subject_with_retry(
    driver: webdriver.Chrome,
    code: str,
    debug: bool,
    careers: Optional[List[str]] = None,
    term_code: str = "SP26",
) -> list:
    """Scrape a subject and return its merged courses.

    A single blank-career ("") search is issued first; PeopleSoft treats that
    as "all careers" and returns UGRD + GRAD + MED + OTHR in one pass,
    provided the career dropdown is set LAST (see search_subject).

    When a search exceeds PeopleSoft's 300-class cap the query is narrowed in
    two stages: first into explicit career levels, then -- for any career that
    still overflows -- into catalog-number ranges. Each stage keeps whatever
    the successful buckets returned.

    Returns:
        - List of Course objects, deduped and merged across every bucket
        - Empty list if nothing succeeded
    """
    if careers is None:
        careers = CAREER_LEVELS
    all_courses: dict = {}  # course_number -> Course
    any_success = False
    overflowed = False

    # The blank pass covers every career at once. Don't narrow it by catalog
    # number here: a partly-successful catalog split would mask the overflow
    # and skip the career split, which is the better partition.
    for career in careers:
        status = _scrape_career(
            driver, code, career, debug, term_code, all_courses,
            allow_catalog_split=(careers != CAREER_LEVELS),
        )
        if status == "ok":
            any_success = True
        elif status == "overflow":
            overflowed = True

    if overflowed and careers == CAREER_LEVELS:
        logger.info("  [%s] Falling back to per-career split", code)
        for career in SPLIT_CAREERS:
            if _scrape_career(
                driver, code, career, debug, term_code, all_courses,
            ) == "ok":
                any_success = True

    if not any_success:
        # None, not [], so the caller records a failure instead of "no
        # classes". An empty list here silently dropped 20 subjects -- ART
        # among them -- while the run reported zero failures.
        return None
    return list(all_courses.values())


def scrape_all_subjects(
    headless: bool = True,
    debug: bool = False,
    subject_codes: Optional[List[str]] = None,
    delay: float = 1.0,
    term_code: str = "SP26",
    resume: bool = False,
    careers: Optional[List[str]] = None,
) -> List[Subject]:
    """Main scraping function with optional resume support."""
    if subject_codes is None:
        subject_codes = SUBJECT_CODES

    # Resume: load checkpoint and skip already-completed subjects
    completed_codes = []
    subjects = []
    failed_subjects = []

    if resume:
        checkpoint = load_checkpoint(term_code)
        if checkpoint:
            completed_codes = checkpoint.get("completed_subjects", [])
            failed_subjects = checkpoint.get("failed_subjects", [])
            logger.info("Resuming: %d subjects already completed, %d previously failed",
                        len(completed_codes), len(failed_subjects))
            # Load previously saved partial results
            output_file = Path(__file__).parent / "archive" / f"courses_{term_code}.json"
            if output_file.exists():
                with open(output_file, "r") as f:
                    prev_data = json.load(f)
                for subj_data in prev_data.get("subjects", []):
                    subj = Subject(
                        code=subj_data["code"],
                        courses=[
                            Course(
                                number=c["number"],
                                title=c.get("title"),
                                sections=[
                                    Section(
                                        time=TimeSlot(**s["time"]) if s.get("time") else None,
                                        location=Location(**s["location"]) if s.get("location") else None,
                                        days=s.get("days", []),
                                        start_date=s.get("start_date", ""),
                                        end_date=s.get("end_date", ""),
                                    )
                                    for s in c.get("sections", [])
                                ],
                            )
                            for c in subj_data.get("courses", [])
                        ],
                    )
                    subjects.append(subj)
            # Derive completed_codes from actually loaded subjects to avoid drift
            loaded_codes = {s.code for s in subjects}
            completed_codes = list(loaded_codes)
            failed_subjects = []
            # Filter to only remaining subjects (previously failed get retried)
            codes_to_scrape = [c for c in subject_codes if c not in loaded_codes]
            logger.info("Remaining subjects to scrape: %d", len(codes_to_scrape))
        else:
            codes_to_scrape = list(subject_codes)
            logger.info("No checkpoint found, starting fresh")
    else:
        codes_to_scrape = list(subject_codes)

    start_time = datetime.now()
    driver = setup_driver(headless=headless)

    total_subjects = len(codes_to_scrape)
    total_courses = sum(len(s.courses) for s in subjects)
    total_sections = sum(sum(len(c.sections) for c in s.courses) for s in subjects)

    try:
        for i, code in enumerate(codes_to_scrape, 1):
            logger.info("[%d/%d] Scraping subject: %s", i, total_subjects, code)

            # Periodically restart the browser to prevent accumulated state
            # from causing chromedriver crashes on long runs.
            if i > 1 and (i - 1) % BROWSER_RESTART_INTERVAL == 0:
                logger.info("Restarting browser after %d subjects to keep session fresh", i - 1)
                try:
                    driver.quit()
                except Exception as e:
                    logger.warning("Error quitting driver before restart: %s", e)
                driver = setup_driver(headless=headless)

            try:
                courses = scrape_subject_with_retry(driver, code, debug=debug, careers=careers, term_code=term_code)
            except WebDriverException as e:
                logger.error("Driver crashed while scraping %s: %s. Restarting...", code, e)
                try:
                    driver.quit()
                except Exception:
                    pass
                driver = setup_driver(headless=headless)
                # Retry this subject once with the fresh driver
                try:
                    courses = scrape_subject_with_retry(driver, code, debug=debug, careers=careers, term_code=term_code)
                except WebDriverException as e2:
                    logger.error("Driver crashed again for %s: %s", code, e2)
                    courses = None  # Signal total failure

            if courses is None:
                # Driver crash; actual failure
                failed_subjects.append(code)
            elif not courses:
                # No results in any career level (legitimately empty or all failed)
                logger.info("  No classes for %s", code)
                completed_codes.append(code)
            else:
                # Filter courses with at least one section with a valid location
                valid_courses = []
                for course in courses:
                    valid_sections = [s for s in course.sections if s.location is not None]
                    if valid_sections:
                        course.sections = valid_sections
                        valid_courses.append(course)

                if valid_courses:
                    subject = Subject(code=code, courses=valid_courses)
                    subjects.append(subject)

                    course_count = len(valid_courses)
                    section_count = sum(len(c.sections) for c in valid_courses)
                    total_courses += course_count
                    total_sections += section_count

                    logger.info("  Found %d courses, %d sections", course_count, section_count)

                completed_codes.append(code)

            # Save checkpoint after each subject
            save_checkpoint(term_code, completed_codes, failed_subjects)

            time.sleep(delay)

    except KeyboardInterrupt:
        logger.warning("Scraping interrupted, saving partial results...")
        interrupted = True
    else:
        interrupted = False
    finally:
        driver.quit()

    duration = datetime.now() - start_time
    logger.info("Scraping complete in %.1fs", duration.total_seconds())
    logger.info("Total: %d subjects, %d courses, %d sections", len(subjects), total_courses, total_sections)
    if failed_subjects:
        logger.warning("Failed subjects (even after %d retries): %s", MAX_RETRIES, failed_subjects)

    return subjects, interrupted, failed_subjects


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Scrape UCF course data')
    parser.add_argument('--headless', action='store_true', default=True,
                        help='Run browser in headless mode')
    parser.add_argument('--no-headless', dest='headless', action='store_false',
                        help='Show browser window')
    parser.add_argument('--debug', action='store_true',
                        help='Save debug screenshots and HTML')
    parser.add_argument('--subjects', nargs='+', default=None,
                        help='Specific subject codes to scrape (default: all)')
    parser.add_argument('--term', default='SP26',
                        help='Term code (e.g., SP26, FA25, SU25)')
    parser.add_argument('--test', action='store_true',
                        help='Test mode: scrape only first 3 subjects')
    parser.add_argument('--resume', action='store_true',
                        help='Resume from last checkpoint if available')
    parser.add_argument('--delay', type=float, default=1.0,
                        help='Delay between subject requests in seconds (default: 1.0)')
    parser.add_argument('--output', default=None,
                        help='Custom output file path (default: archive/courses_{term}.json). '
                             'Use this to scrape into a separate file without overwriting existing data.')
    parser.add_argument('--careers', nargs='+', default=None,
                        choices=['', 'UGRD', 'GRAD', 'MED', 'OTHR'],
                        help='Career levels to query (default: [""] blank = all careers). '
                             'Override only for debugging a specific career.')

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    subject_codes = args.subjects
    if args.test:
        subject_codes = SUBJECT_CODES[:3]

    logger.info("Starting UCF course scraper...")
    logger.info("Press Ctrl+C to stop and save partial results")

    subjects, interrupted, failed = scrape_all_subjects(
        headless=args.headless,
        debug=args.debug,
        subject_codes=subject_codes,
        delay=args.delay,
        term_code=args.term,
        resume=args.resume,
        careers=args.careers,
    )

    output_path = Path(args.output) if args.output else None
    save_data(subjects, term_code=args.term, output_path=output_path)

    # Only clean up checkpoint on full successful completion (no failures, not interrupted)
    if not interrupted and not failed:
        delete_checkpoint(args.term)
    elif failed:
        logger.warning(
            "Checkpoint preserved so you can resume failed subjects with: python scraper.py --resume --term %s",
            args.term,
        )
