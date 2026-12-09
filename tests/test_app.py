import os
from uuid import uuid4

import pytest
from selenium import webdriver
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    StaleElementReferenceException,
)
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


BASE_URL = os.environ.get(
    "BASE_URL", "http://web:8000"
).rstrip("/")

DUE_DATE = "2035-06-15"
DESCRIPTION = "Created by the Selenium functional tests."


@pytest.fixture
def browser():
    options = Options()
    options.binary_location = "/usr/bin/chromium"

    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")

    options.page_load_strategy = "eager"

    driver = webdriver.Chrome(
        service=Service("/usr/bin/chromedriver"),
        options=options
    )

    driver.set_page_load_timeout(30)

    try:
        yield driver
    finally:
        driver.quit()


@pytest.fixture
def wait(browser):
    return WebDriverWait(browser, 25)


def open_dashboard(browser, wait):
    browser.get(f"{BASE_URL}/")

    wait.until(
        EC.visibility_of_element_located(
            (By.ID, "task-list")
        )
    )


def task_heading(title):
    return (
        By.XPATH,
        f'//*[@id="task-list"]//article//h3'
        f'[starts-with(@id, "task-title-") '
        f'and text()="{title}"]',
    )


def task_id_from_heading(heading):
    return heading.get_attribute("id").removeprefix(
        "task-title-"
    )


def click(wait, element_id):
    def attempt_click(driver):
        try:
            element = EC.element_to_be_clickable(
                (By.ID, element_id)
            )(driver)

            if not element:
                return False

            driver.execute_script(
                "arguments[0].scrollIntoView("
                "{block: 'center', inline: 'center', "
                "behavior: 'instant'});",
                element
            )

            element.click()
            return True

        except (
            ElementClickInterceptedException,
            StaleElementReferenceException,
        ):
            return False

    wait.until(
        attempt_click,
        message=f"Unable to click element: {element_id}"
    )


def wait_for_feedback(wait, message):
    wait.until(
        EC.text_to_be_present_in_element(
            (By.ID, "task-feedback"),
            message
        )
    )


def delete_task(wait, task_id):
    click(wait, f"delete-task-{task_id}")

    confirmation = wait.until(
        EC.alert_is_present()
    )

    confirmation_text = confirmation.text
    confirmation.accept()

    wait_for_feedback(wait, "Task deleted.")

    wait.until(
        EC.invisibility_of_element_located(
            (By.ID, f"task-{task_id}")
        )
    )

    assert "Delete this task?" in confirmation_text


@pytest.fixture
def task_title(browser, wait):
    title = f"Selenium {uuid4().hex}"

    yield title

    open_dashboard(browser, wait)

    task_ids = [
        task_id_from_heading(heading)
        for owned_title in (
            title,
            f"{title} edited"
        )
        for heading in browser.find_elements(
            *task_heading(owned_title)
        )
    ]

    for task_id in task_ids:
        delete_task(wait, task_id)


def fill_task_form(
    browser, wait, title, description, due_date
):
    for element_id, value in (
        ("task-title", title),
        ("task-description", description),
    ):
        field = wait.until(
            EC.visibility_of_element_located(
                (By.ID, element_id)
            )
        )

        field.clear()
        field.send_keys(value)

    due_field = wait.until(
        EC.visibility_of_element_located(
            (By.ID, "task-due_date")
        )
    )

    browser.execute_script(
        "arguments[0].value = arguments[1];",
        due_field,
        due_date
    )

    click(wait, "save-task")


def add_task(browser, wait, title):
    open_dashboard(browser, wait)

    fill_task_form(
        browser,
        wait,
        title,
        DESCRIPTION,
        DUE_DATE
    )

    wait_for_feedback(wait, "Task added.")

    heading = wait.until(
        EC.visibility_of_element_located(
            task_heading(title)
        )
    )

    return task_id_from_heading(heading)


def assert_task_details(
    browser, task_id, title, description, due_date
):
    assert browser.find_element(
        By.ID, f"task-title-{task_id}"
    ).text == title

    assert browser.find_element(
        By.ID, f"task-description-{task_id}"
    ).text == description

    due = browser.find_element(
        By.ID, f"task-due-{task_id}"
    )

    assert due.get_attribute("datetime") == due_date


# TC01: Add a new task
def test_add_task(browser, wait, task_title):
    task_id = add_task(
        browser, wait, task_title
    )

    assert_task_details(
        browser,
        task_id,
        task_title,
        DESCRIPTION,
        DUE_DATE
    )

    assert browser.find_element(
        By.ID, f"task-status-{task_id}"
    ).text == "Pending"


# TC02: Edit an existing task
def test_edit_task(browser, wait, task_title):
    task_id = add_task(
        browser, wait, task_title
    )

    click(wait, f"edit-task-{task_id}")

    wait.until(
        EC.text_to_be_present_in_element(
            (By.ID, "form-heading"),
            "Edit task"
        )
    )

    edited_title = f"{task_title} edited"
    edited_description = (
        "Updated by the Selenium functional tests."
    )
    edited_due_date = "2035-06-22"

    fill_task_form(
        browser,
        wait,
        edited_title,
        edited_description,
        edited_due_date
    )

    wait_for_feedback(wait, "Changes saved.")

    assert_task_details(
        browser,
        task_id,
        edited_title,
        edited_description,
        edited_due_date
    )


# TC03: Mark a task as completed
def test_mark_task_completed(
    browser, wait, task_title
):
    task_id = add_task(
        browser, wait, task_title
    )

    click(wait, f"toggle-task-{task_id}")

    wait_for_feedback(
        wait, "Task marked completed."
    )

    assert browser.find_element(
        By.ID, f"task-status-{task_id}"
    ).text == "Completed"


# TC04: Delete a task
def test_delete_task(browser, wait, task_title):
    task_id = add_task(
        browser, wait, task_title
    )

    delete_task(wait, task_id)

    assert not browser.find_elements(
        *task_heading(task_title)
    )
