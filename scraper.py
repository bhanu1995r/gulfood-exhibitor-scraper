from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.edge.service import Service
from openpyxl import Workbook, load_workbook
import time
import os

# Import configs & utils
from config import *
from utils import load_progress, save_progress, wait_ajax

# ================= DRIVER SETUP =================
def setup_driver():
    service = Service(EDGEDRIVER_PATH)
    driver = webdriver.Edge(service=service)
    driver.maximize_window()
    driver.get(URL)
    return driver, WebDriverWait(driver, 30)


# ================= SAFE CLICK =================
def safe_click(driver, wait, xpath):
    element = wait.until(EC.presence_of_element_located((By.XPATH, xpath)))
    
    driver.execute_script("""
        arguments[0].scrollIntoView({
            behavior: 'instant',
            block: 'center'
        });
    """, element)

    time.sleep(1)

    try:
        wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
        element.click()
    except:
        driver.execute_script("arguments[0].click();", element)


# ================= EXCEL SETUP =================
def setup_excel():
    if os.path.exists(EXCEL_PATH):
        wb = load_workbook(EXCEL_PATH)
        ws = wb.active
    else:
        wb = Workbook()
        ws = wb.active
        ws.append([
            "Country", "Filter", "Venue", "Sector",
            "Company", "Stand", "Website", "LinkedIn"
        ])
        wb.save(EXCEL_PATH)

    print("📊 Excel ready")
    return wb, ws


# ================= DATA CHECK =================
def is_data_present(driver, wait):
    wait.until(EC.presence_of_element_located((By.ID, "category_listing")))

    no_data = driver.find_elements(By.XPATH, "//strong[text()='No Records Found']")
    return len(no_data) == 0


# ================= PAGE COUNT =================
def get_total_pages(driver):
    try:
        info = driver.find_element(By.CSS_SELECTOR, "div.pagination-info").text
        total = int(info.split("of")[1].strip())
        pages = (total + RECORDS_PER_PAGE - 1) // RECORDS_PER_PAGE
        return pages
    except:
        return 1


# ================= COMPANY DETAILS =================
def open_company_tab_and_extract(driver, wait, url):
    main_tab = driver.current_window_handle

    driver.execute_script("window.open(arguments[0]);", url)
    driver.switch_to.window(driver.window_handles[-1])

    website, linkedin = "", ""

    try:
        wait.until(EC.presence_of_element_located((By.CLASS_NAME, "social_media_block")))

        try:
            website = driver.find_element(
                By.XPATH, "//li[contains(@class,'social_website')]//a"
            ).get_attribute("href")
        except:
            pass

        try:
            linkedin = driver.find_element(
                By.XPATH, "//a[contains(@class,'linkdin_link')]"
            ).get_attribute("href")
        except:
            pass

    except:
        pass

    driver.close()
    driver.switch_to.window(main_tab)

    wait.until(EC.presence_of_element_located((By.ID, "category_listing")))

    return website, linkedin


# ================= EXTRACT CURRENT PAGE =================
def extract_companies_on_page(driver, wait):
    results = []

    cards = driver.find_elements(By.XPATH, "//div[contains(@class,'img-event')]")

    for i in range(len(cards)):
        cards = driver.find_elements(By.XPATH, "//div[contains(@class,'img-event')]")
        card = cards[i]

        try:
            name_elem = card.find_element(By.XPATH, ".//a[contains(@class,'exb-title')]")
            company_name = name_elem.text.strip()
            company_url = name_elem.get_attribute("href")
        except:
            continue

        try:
            stand = card.find_element(
                By.XPATH, ".//a[contains(@href,'by-vendor-id')]"
            ).text.strip()
        except:
            stand = ""

        website, linkedin = open_company_tab_and_extract(driver, wait, company_url)

        print(f"✔ {company_name[:30]:30} | {stand:20}")

        results.append((company_name, stand, website, linkedin))

    return results


# ================= EXTRACT ALL PAGES =================
def extract_all_pages(driver, wait):
    all_data = []
    total_pages = get_total_pages(driver)

    print(f"   🔢 Total Pages: {total_pages}")

    for page in range(total_pages):
        wait_ajax()
        all_data.extend(extract_companies_on_page(driver, wait))

        if page < total_pages - 1:
            try:
                safe_click(driver, wait, "//li[@class='page-item']/a[text()='»']")
                wait_ajax()
            except:
                print("⚠ Pagination ended early")
                break

    return all_data


# ================= FILTER SETUP =================
def setup_filters(driver, wait):
    # Open Country filter
    safe_click(driver, wait, "//label[span[text()='Country']]")
    countries = wait.until(EC.presence_of_all_elements_located(
        (By.XPATH, "//input[contains(@class,'sub-check-country')]")
    ))

    # Open Venue filter
    safe_click(driver, wait, "//label[span[text()='Search by Venue/Sectors']]")
    wait.until(EC.presence_of_element_located((By.ID, "dubai_exhibition_centre")))

    # Select venue
    safe_click(driver, wait, f"//label[span[text()='{VENUE}']]")

    # Expand sectors
    safe_click(driver, wait,
        f"//span[contains(@class,'fa-angle-right') and ancestor::div[label[span[text()='{VENUE}']]]]"
    )

    sector_elements = wait.until(EC.presence_of_all_elements_located(
        (By.XPATH, "//div[@id='dubai_exhibition_centre']//input[contains(@class,'subsub-check-venue')]")
    ))

    sector_names = [s.get_attribute("data-sector-name") for s in sector_elements]

    return countries, sector_names


# ================= MAIN EXECUTION =================
def main():
    driver, wait = setup_driver()
    wb, ws = setup_excel()

    countries, sector_names = setup_filters(driver, wait)

    start_index = load_progress(PROGRESS_FILE)
    print(f"🔁 Resuming from country index: {start_index}")

    for idx in range(start_index, len(countries)):
        countries = driver.find_elements(By.XPATH, "//input[contains(@class,'sub-check-country')]")
        country = countries[idx]
        country_name = country.get_attribute("data-country-name")

        print(f"\n🌍 Processing: {country_name}")

        driver.execute_script("arguments[0].click();", country)
        wait_ajax()

        for sector in sector_names:
            sector_box = driver.find_element(
                By.XPATH, f"//input[@data-sector-name='{sector}']"
            )

            driver.execute_script("arguments[0].click();", sector_box)
            wait_ajax()

            if is_data_present(driver, wait):
                companies = extract_all_pages(driver, wait)

                for name, stand, website, linkedin in companies:
                    ws.append([
                        country_name,
                        "Search by Venue/Sectors",
                        VENUE,
                        sector,
                        name,
                        stand,
                        website,
                        linkedin
                    ])

            # Uncheck sector
            driver.execute_script("arguments[0].click();", sector_box)
            wait_ajax()

        # Uncheck country
        driver.execute_script("arguments[0].click();", country)

        wb.save(EXCEL_PATH)
        save_progress(PROGRESS_FILE, idx + 1)

        print(f"💾 Saved: {country_name}")

    driver.quit()
    print("✅ Scraping completed successfully")


# ================= RUN =================
if __name__ == "__main__":
    main()