import os
import logging
from unittest.mock import patch
from playwright.sync_api import expect, sync_playwright
from trytond import backend
import trytond.config as config
from trytond.modules.voyager.tests.tools import WebTestCase
from proteus import Model
from trytond.modules.company.tests.tools import create_company, get_company
from trytond.tests.tools import  set_user

logger = logging.getLogger(__name__)

class TestPivot(WebTestCase):
    modules = ['babi']
    # Loading the pivot also waits for HTMX and Tailwind from external CDNs.
    navigation_timeout = 120_000

    @classmethod
    def setUpClass(self):
        super().setUpClass()
        expect.set_options(timeout=self.timeout)

        #Company = Model.get('company.company')
        print(f'USER: {self.user} | PASSWORD: {self.password}')

        # Create company
        company = create_company()
        company = get_company()

        # Set employee
        User = Model.get('res.user')
        Party = Model.get('party.party')
        Employee = Model.get('company.employee')
        Group = Model.get('res.group')
        group = Group(name='Employees')
        group.save()
        employee_party = Party(name="Employee")
        employee_party.save()
        employee = Employee(party=employee_party)
        employee.save()
        user = User.find([('login', '=', self.user)])[0]
        user.employees.append(employee)
        user.employee = employee
        user.companies.append(company)
        user.company = company
        user.groups.append(group)
        user.save()
        set_user(user)

        # Create table
        Table = Model.get('babi.table')
        table = Table()
        table.name = 'User'
        table.type = 'table'
        table.query = 'SELECT id, employee, company, name FROM res_user'
        table.save()
        table.click('compute')

        # Create site
        Site = Model.get('www.site')
        site = Site(name="Babi", type="babi_pivot", url="0.0.0.0:5000")
        site.save()

    # Tests
    # We cant use the browser decorator from nantic_connection because we need
    # to modify the browser context and set the http_credentials needed to
    # enter to the babi website.
    def test_01(self):
        with sync_playwright() as playwright:
            headless = (config.getboolean('nantic_connection',
                'test_headless', default=False) or
                    'DISPLAY' not in os.environ)

            browser = playwright.firefox.launch(headless=headless)
            context = browser.new_context(
                locale='en-US',
                http_credentials={
                    "username": self.user,
                    "password": self.password,
                }
            )
            context.set_default_navigation_timeout(self.navigation_timeout)
            page = context.new_page()
            page.goto(f'{self.base_url}/{self.database}/babi/pivot/__user/null')
            page.wait_for_load_state('load')
            expect(page.get_by_role("main")).to_contain_text("User")
            self.assertIn('hidden',
                page.locator("#sidebar").get_attribute("class"))
            self.assertNotIn('hidden',
                page.locator("#toggle_sidebar").get_attribute("class"))
            expect(page.get_by_text("Parameters", exact=True)).to_have_count(0)
            header_x = page.locator("#header_x")
            header_x.locator("a[hx-post*='/open_field_selection/x/']").click()
            modal_heading = page.get_by_role("heading",
                name="Select a field to add:")
            expect(modal_heading).to_have_count(1)
            self.assertEqual(
                page.locator("#field_selection_x a[title='Close']")
                .get_attribute("title"),
                "Close")
            page.locator("#field_selection_x").get_by_role("link",
                name="Cancel").click()
            expect(modal_heading).to_have_count(0)
            self.assertEqual(
                page.locator("button[title='Compute']").get_attribute(
                    "title"),
                "Compute")
            self.assertEqual(
                page.locator("a[title='Swap rows and columns']").get_attribute(
                    "title"),
                "Swap rows and columns")
            self.assertEqual(
                page.locator("a[title='Clear configuration']").get_attribute(
                    "title"),
                "Clear configuration")
            compute_box = page.locator("button[title='Compute']").bounding_box()
            swap_box = page.locator(
                "a[title='Swap rows and columns']").bounding_box()
            clear_box = page.locator(
                "a[title='Clear configuration']").bounding_box()
            self.assertIsNotNone(compute_box)
            self.assertIsNotNone(swap_box)
            self.assertIsNotNone(clear_box)
            self.assertAlmostEqual(compute_box['y'], swap_box['y'], delta=1)
            self.assertAlmostEqual(compute_box['y'], clear_box['y'], delta=1)
            self.assertAlmostEqual(
                compute_box['height'], swap_box['height'], delta=1)
            self.assertAlmostEqual(
                compute_box['height'], clear_box['height'], delta=1)
            header_x.locator("a[hx-post*='/open_field_selection/x/']").click()
            page.locator("#field_selection_x #field").select_option('name')
            page.locator("#field_selection_x button[type='submit']").click()
            page.wait_for_load_state('load')
            self.assertEqual(
                page.locator("a[title='Clear configuration']")
                .get_attribute("title"),
                "Clear configuration")

    def test_02_add_measure(self):
        with sync_playwright() as playwright:
            headless = (config.getboolean('nantic_connection',
                'test_headless', default=False) or
                    'DISPLAY' not in os.environ)

            browser = playwright.firefox.launch(headless=headless)
            context = browser.new_context(
                locale='en-US',
                http_credentials={
                    "username": self.user,
                    "password": self.password,
                }
            )
            context.set_default_navigation_timeout(self.navigation_timeout)
            page = context.new_page()
            page.goto(f'{self.base_url}/{self.database}/babi/pivot/__user/null')
            page.wait_for_load_state('load')

            header_measure = page.locator("#header_measure")
            header_measure.locator(
                "a[hx-post*='/open_field_selection/measure/']").click()
            expect(page.locator("#field_selection_measure")).to_contain_text(
                "Select a field to add:")

            page.locator("#field_selection_measure #field").select_option(
                index=0)
            page.locator("#field_selection_measure button[type='submit']").click()
            page.wait_for_load_state('load')

            expect(page.locator("body")).not_to_contain_text(
                "Internal Server Error")
            expect(page.locator("#header_measure")).to_contain_text("Sum")

    def test_03_add_measure_with_over_field(self):
        with sync_playwright() as playwright:
            headless = (config.getboolean('nantic_connection',
                'test_headless', default=False) or
                    'DISPLAY' not in os.environ)

            browser = playwright.firefox.launch(headless=headless)
            context = browser.new_context(
                locale='en-US',
                http_credentials={
                    "username": self.user,
                    "password": self.password,
                }
            )
            context.set_default_navigation_timeout(self.navigation_timeout)
            page = context.new_page()
            page.goto(f'{self.base_url}/{self.database}/babi/pivot/__user/null')
            page.wait_for_load_state('load')

            header_x = page.locator("#header_x")
            header_x.locator("a[hx-post*='/open_field_selection/x/']").click()
            page.locator("#field_selection_x #field").select_option('name')
            page.locator("#field_selection_x button[type='submit']").click()
            page.wait_for_load_state('load')

            header_measure = page.locator("#header_measure")
            header_measure.locator(
                "a[hx-post*='/open_field_selection/measure/']").click()
            expect(page.locator("#field_selection_measure")).to_contain_text(
                "Select a field to add:")

            page.locator("#field_selection_measure #field").select_option('id')
            page.locator("#field_selection_measure #measure").select_option(
                'count')
            page.locator("#field_selection_measure #over_field").select_option(
                'company')
            page.locator("#field_selection_measure button[type='submit']").click()
            page.wait_for_load_state('load')

            expect(page.locator("body")).not_to_contain_text(
                "Internal Server Error")
            expect(page.locator("#header_measure")).to_contain_text(
                "Count / Company")

    def test_04_reuse_measure_field(self):
        with sync_playwright() as playwright:
            headless = (config.getboolean('nantic_connection',
                'test_headless', default=False) or
                    'DISPLAY' not in os.environ)

            browser = playwright.firefox.launch(headless=headless)
            context = browser.new_context(
                locale='en-US',
                http_credentials={
                    "username": self.user,
                    "password": self.password,
                }
            )
            context.set_default_navigation_timeout(self.navigation_timeout)
            page = context.new_page()
            page.goto(f'{self.base_url}/{self.database}/babi/pivot/__user/null')
            page.wait_for_load_state('load')

            header_x = page.locator("#header_x")
            header_x.locator("a[hx-post*='/open_field_selection/x/']").click()
            page.locator("#field_selection_x #field").select_option('company')
            page.locator("#field_selection_x button[type='submit']").click()
            page.wait_for_load_state('load')

            header_measure = page.locator("#header_measure")
            header_measure.locator(
                "a[hx-post*='/open_field_selection/measure/']").click()
            page.locator("#field_selection_measure #field").select_option(
                'company')
            page.locator("#field_selection_measure button[type='submit']").click()
            page.wait_for_load_state('load')

            header_measure.locator(
                "a[hx-post*='/open_field_selection/measure/']").click()
            page.locator("#field_selection_measure #field").select_option(
                'company')
            page.locator("#field_selection_measure #measure").select_option(
                'count')
            page.locator("#field_selection_measure button[type='submit']").click()
            page.wait_for_load_state('load')

            expect(page.locator("body")).not_to_contain_text(
                "Internal Server Error")
            expect(page.locator("#header_measure")).to_contain_text("Sum")
            expect(page.locator("#header_measure")).to_contain_text("Count")

    def test_05_axis_fields_allow_measures_but_remain_unique(self):
        with sync_playwright() as playwright:
            headless = (config.getboolean('nantic_connection',
                'test_headless', default=False) or
                    'DISPLAY' not in os.environ)

            browser = playwright.firefox.launch(headless=headless)
            context = browser.new_context(
                locale='en-US',
                http_credentials={
                    "username": self.user,
                    "password": self.password,
                }
            )
            context.set_default_navigation_timeout(self.navigation_timeout)
            page = context.new_page()
            page.goto(f'{self.base_url}/{self.database}/babi/pivot/__user/null')
            page.wait_for_load_state('load')

            header_measure = page.locator("#header_measure")
            header_measure.locator(
                "a[hx-post*='/open_field_selection/measure/']").click()
            page.locator("#field_selection_measure #field").select_option(
                'company')
            page.locator("#field_selection_measure button[type='submit']").click()
            page.wait_for_load_state('load')

            header_x = page.locator("#header_x")
            header_x.locator("a[hx-post*='/open_field_selection/x/']").click()
            expect(page.locator(
                "#field_selection_x #field option[value='company']"
                )).to_have_count(1)
            page.locator("#field_selection_x #field").select_option('company')
            page.locator("#field_selection_x button[type='submit']").click()
            page.wait_for_load_state('load')

            header_property = page.locator("#header_property")
            header_property.locator(
                "a[hx-post*='/open_field_selection/property/']").click()
            expect(page.locator(
                "#field_selection_property #field option[value='company']"
                )).to_have_count(0)
            page.locator("#field_selection_property").get_by_role("link",
                name="Cancel").click()
            expect(page.locator("#field_selection_property")).to_be_empty()

            header_y = page.locator("#header_y")
            header_y.locator("a[hx-post*='/open_field_selection/y/']").click()
            expect(page.locator(
                "#field_selection_y #field option[value='company']"
                )).to_have_count(0)

            expect(page.locator("body")).not_to_contain_text(
                "Internal Server Error")
            expect(page.locator("#header_x")).to_contain_text("Company")

    def test_06_reorder_measures(self):
        with sync_playwright() as playwright:
            headless = (config.getboolean('nantic_connection',
                'test_headless', default=False) or
                    'DISPLAY' not in os.environ)

            browser = playwright.firefox.launch(headless=headless)
            context = browser.new_context(
                locale='en-US',
                http_credentials={
                    "username": self.user,
                    "password": self.password,
                }
            )
            context.set_default_navigation_timeout(self.navigation_timeout)
            page = context.new_page()
            page.goto(f'{self.base_url}/{self.database}/babi/pivot/__user/null')
            page.wait_for_load_state('load')

            header_measure = page.locator("#header_measure")
            header_measure.locator(
                "a[hx-post*='/open_field_selection/measure/']").click()
            page.locator("#field_selection_measure #field").select_option(
                'company')
            page.locator("#field_selection_measure button[type='submit']").click()
            page.wait_for_load_state('load')

            header_measure.locator(
                "a[hx-post*='/open_field_selection/measure/']").click()
            page.locator("#field_selection_measure #field").select_option(
                'company')
            page.locator("#field_selection_measure #measure").select_option(
                'count')
            page.locator("#field_selection_measure button[type='submit']").click()
            page.wait_for_load_state('load')

            measure_rows = page.locator("#header_measure tbody tr")
            expect(measure_rows).to_have_count(2)
            expect(measure_rows.nth(0)).to_contain_text("Sum")
            expect(measure_rows.nth(1)).to_contain_text("Count")

            measure_rows.nth(1).locator(
                "a[href*='/level/up/measures/']").click()
            page.wait_for_load_state('load')

            measure_rows = page.locator("#header_measure tbody tr")
            expect(page.locator("body")).not_to_contain_text(
                "Internal Server Error")
            expect(measure_rows.nth(0)).to_contain_text("Count")
            expect(measure_rows.nth(1)).to_contain_text("Sum")

    def test_07_download_document(self):
        if backend.name == 'sqlite':
            self.skipTest('Download report not supported on sqlite')

        Table = Model.get('babi.table')
        Pivot = Model.get('babi.pivot')
        RowDimension = Model.get('babi.pivot.row_dimension')
        Measure = Model.get('babi.pivot.measure')

        table = Table.find([('name', '=', 'User')])[0]
        fields = {f.internal_name: f for f in table.fields_}
        row_field = fields.get('name') or next(iter(fields.values()))
        measure_field = fields.get('id') or row_field

        pivot = Pivot(table=table, name='Test Download')
        pivot.save()
        row = RowDimension(pivot=pivot, field=row_field)
        row.save()
        measure = Measure(pivot=pivot, field=measure_field, aggregate='count')
        measure.save()

        pivot = Pivot(pivot.id)
        pivot_url = pivot.url
        assert pivot_url and not pivot_url.endswith('/null')

        with sync_playwright() as playwright:
            headless = (config.getboolean('nantic_connection',
                'test_headless', default=False) or
                    'DISPLAY' not in os.environ)

            browser = playwright.firefox.launch(headless=headless)
            context = browser.new_context(
                locale='en-US',
                http_credentials={
                    "username": self.user,
                    "password": self.password,
                }
            )
            context.set_default_navigation_timeout(self.navigation_timeout)
            page = context.new_page()
            page.goto(pivot_url)
            page.wait_for_load_state('load')

            download = page.locator("a[href*='/babi/pivot/download/']").first
            expect(download).to_have_attribute('href',
                lambda v: v is not None and v.endswith('/xlsx'))

    def test_08_button_tooltips(self):
        with sync_playwright() as playwright:
            headless = (config.getboolean('nantic_connection',
                'test_headless', default=False) or
                    'DISPLAY' not in os.environ)

            browser = playwright.firefox.launch(headless=headless)
            context = browser.new_context(
                locale='en-US',
                http_credentials={
                    "username": self.user,
                    "password": self.password,
                }
            )
            context.set_default_navigation_timeout(self.navigation_timeout)
            page = context.new_page()
            page.goto(f'{self.base_url}/{self.database}/babi/pivot/__user/null')
            page.wait_for_load_state('load')

            self.assertEqual(
                page.locator("#toggle_sidebar").get_attribute("title"),
                "Show sidebar")
            page.locator("#toggle_sidebar").click()
            self.assertEqual(
                page.locator("#sidebar button[title='Hide sidebar']")
                .get_attribute("title"),
                "Hide sidebar")
            self.assertEqual(
                page.locator("button[title='Compute']").get_attribute(
                    "title"),
                "Compute")
            self.assertEqual(
                page.locator("a[title='Swap rows and columns']")
                .get_attribute("title"),
                "Swap rows and columns")
            self.assertEqual(
                page.locator("a[title='Clear configuration']")
                .get_attribute("title"),
                "Clear configuration")
            self.assertEqual(
                page.locator("#header_x a[title='Add row']")
                .get_attribute("title"),
                "Add row")
            self.assertEqual(
                page.locator("#header_y a[title='Add column']")
                .get_attribute("title"),
                "Add column")
            self.assertEqual(
                page.locator("#header_measure a[title='Add measure']")
                .get_attribute("title"),
                "Add measure")
            self.assertEqual(
                page.locator("#header_property a[title='Add property']")
                .get_attribute("title"),
                "Add property")

            header_x = page.locator("#header_x")
            header_x.locator("a[hx-post*='/open_field_selection/x/']").click()
            page.locator("#field_selection_x #field").select_option('name')
            page.locator("#field_selection_x button[type='submit']").click()
            page.wait_for_load_state('load')

            header_x.locator("a[hx-post*='/open_field_selection/x/']").click()
            page.locator("#field_selection_x #field").select_option('company')
            page.locator("#field_selection_x button[type='submit']").click()
            page.wait_for_load_state('load')

            header_measure = page.locator("#header_measure")
            header_measure.locator(
                "a[hx-post*='/open_field_selection/measure/']").click()
            page.locator("#field_selection_measure #field").select_option('id')
            page.locator("#field_selection_measure button[type='submit']").click()
            page.wait_for_load_state('load')

            header_measure.locator(
                "a[hx-post*='/open_field_selection/measure/']").click()
            page.locator("#field_selection_measure #field").select_option('id')
            page.locator("#field_selection_measure #measure").select_option(
                'count')
            page.locator("#field_selection_measure button[type='submit']").click()
            page.wait_for_load_state('load')

            expect(page.locator("#header_x a[title='Remove row']")).to_have_count(2)
            expect(page.locator("#header_x a[title='Move row up']")).to_have_count(1)
            expect(page.locator("#header_x a[title='Move row down']")).to_have_count(1)
            expect(page.locator("#header_measure a[title='Remove measure']")).to_have_count(2)
            expect(page.locator("#header_measure a[title='Move measure up']")).to_have_count(1)
            expect(page.locator("#header_measure a[title='Move measure down']")).to_have_count(1)
            self.assertGreater(
                page.locator("#header_order a[title='Change order direction']")
                .count(), 0)
            self.assertGreater(
                page.locator("#header_order a[title='Move order up']").count(),
                0)
            self.assertGreater(
                page.locator("#header_order a[title='Move order down']").count(),
                0)
            self.assertEqual(
                page.locator("#pivot_table a[title='Expand all']")
                .get_attribute("title"),
                "Expand all")
            self.assertEqual(
                page.locator("#pivot_table a[title='Collapse all']")
                .get_attribute("title"),
                "Collapse all")
            self.assertEqual(
                page.locator("#pivot_table a[title='Download']")
                .get_attribute("title"),
                "Download")
            expect(page.locator("body")).not_to_contain_text(
                "Internal Server Error")

    def test_09_percentile_text_field_renders_hint(self):
        with sync_playwright() as playwright:
            headless = (config.getboolean('nantic_connection',
                'test_headless', default=False) or
                    'DISPLAY' not in os.environ)

            browser = playwright.firefox.launch(headless=headless)
            context = browser.new_context(
                locale='en-US',
                http_credentials={
                    "username": self.user,
                    "password": self.password,
                }
            )
            context.set_default_navigation_timeout(self.navigation_timeout)
            page = context.new_page()
            page.goto(f'{self.base_url}/{self.database}/babi/pivot/__user/null')
            page.wait_for_load_state('load')

            header_x = page.locator("#header_x")
            header_x.locator("a[hx-post*='/open_field_selection/x/']").click()
            page.locator("#field_selection_x #field").select_option('id')
            page.locator("#field_selection_x button[type='submit']").click()
            page.wait_for_load_state('load')

            header_measure = page.locator("#header_measure")
            header_measure.locator(
                "a[hx-post*='/open_field_selection/measure/']").click()
            page.locator("#field_selection_measure #field").select_option(
                'name')
            page.locator("#field_selection_measure #measure").select_option(
                'percentile')
            expect(page.locator("#field_selection_measure #percentile")
                ).to_be_visible()
            page.locator("#field_selection_measure #percentile").fill('90')

            with patch('trytond.modules.babi.cube.Cube.build',
                    side_effect=Exception(
                        'function percentile_cont(numeric, character '
                        'varying) does not exist')):
                page.locator(
                    "#field_selection_measure button[type='submit']").click()
                page.wait_for_load_state('load')

            expect(page.locator("body")).not_to_contain_text(
                "Internal Server Error")
            expect(page.locator("body")).to_contain_text(
                "Error building the cube:")
            expect(page.locator("body")).to_contain_text(
                "HINT: You are trying to calculate percentile or median of a "
                "text type field, please try with a numeric type field or "
                "change the operation.")

    def test_10_small_pivot_has_no_horizontal_scroll(self):
        with sync_playwright() as playwright:
            headless = (config.getboolean('nantic_connection',
                'test_headless', default=False) or
                    'DISPLAY' not in os.environ)

            browser = playwright.firefox.launch(headless=headless)
            context = browser.new_context(
                locale='en-US',
                http_credentials={
                    "username": self.user,
                    "password": self.password,
                }
            )
            context.set_default_navigation_timeout(self.navigation_timeout)
            page = context.new_page()
            page.goto(f'{self.base_url}/{self.database}/babi/pivot/__user/null')
            page.wait_for_load_state('load')

            header_x = page.locator("#header_x")
            header_x.locator("a[hx-post*='/open_field_selection/x/']").click()
            page.locator("#field_selection_x #field").select_option('name')
            page.locator("#field_selection_x button[type='submit']").click()
            page.wait_for_load_state('load')

            header_measure = page.locator("#header_measure")
            header_measure.locator(
                "a[hx-post*='/open_field_selection/measure/']").click()
            page.locator("#field_selection_measure #field").select_option('id')
            page.locator("#field_selection_measure #measure").select_option(
                'count')
            page.locator("#field_selection_measure button[type='submit']").click()
            page.wait_for_load_state('load')

            overflow = page.locator("#pivot_table").evaluate("""
                (el) => {
                    const container = el.parentElement;
                    return container.scrollWidth - container.clientWidth;
                }
            """)
            self.assertLessEqual(overflow, 1)
            expect(page.locator("body")).not_to_contain_text(
                "Internal Server Error")

            page.set_viewport_size({'width': 360, 'height': 720})
            page.emulate_media(color_scheme='dark')
            expect(page.locator('html')).to_have_attribute('data-theme', 'dark')
            expect(page.locator('#pivot_table td').first).to_have_css(
                'color', 'rgb(230, 233, 237)')
            content = page.locator('.pivot-content')
            self.assertTrue(content.evaluate(
                'el => el.scrollWidth <= el.clientWidth'))
            page.locator('#toggle_sidebar').click()
            expect(content).to_be_hidden()
            page.locator('#sidebar button').first.click()
            expect(content).to_be_visible()
            header_x.locator("a[hx-post*='/open_field_selection/x/']").click()
            dialog = page.locator('#field_selection_x form')
            expect(dialog).to_be_visible()
            self.assertTrue(dialog.evaluate(
                'el => el.scrollWidth <= el.clientWidth'))
            page.emulate_media(color_scheme='light')
            expect(page.locator('html')).to_have_attribute('data-theme', 'light')

    def test_11_parameterized_table_can_save_configuration(self):
        Table = Model.get('babi.table')
        Pivot = Model.get('babi.pivot')
        RowDimension = Model.get('babi.pivot.row_dimension')
        Measure = Model.get('babi.pivot.measure')
        User = Model.get('res.user')

        base_table = Table.find([('name', '=', 'User')])[0]
        fields = {field.internal_name: field for field in base_table.fields_}
        row_field = fields['name']
        measure_field = fields['id']

        pivot = Pivot(table=base_table, name='Base Pivot')
        pivot.save()
        row = RowDimension(pivot=pivot, field=row_field)
        row.save()
        measure = Measure(pivot=pivot, field=measure_field, aggregate='count')
        measure.save()

        base_table = Table(base_table.id)
        self.assertEqual(len(base_table.pivots), 1)

        user = User.find([('login', '=', self.user)])[0]
        param_table, = Table.duplicate([base_table], default={
                'internal_name': 'parametrized_save_configuration',
                'parameters': {'company': get_company().id},
                'crons': [],
                'base_table': base_table.id,
                'parametrized_user': user.id,
                })

        with sync_playwright() as playwright:
            headless = (config.getboolean('nantic_connection',
                'test_headless', default=False) or
                    'DISPLAY' not in os.environ)

            browser = playwright.firefox.launch(headless=headless)
            context = browser.new_context(
                locale='en-US',
                http_credentials={
                    "username": self.user,
                    "password": self.password,
                }
            )
            context.set_default_navigation_timeout(self.navigation_timeout)
            page = context.new_page()
            page.goto(f'{self.base_url}/{self.database}/babi/pivot/'
                f'{param_table.table_name}/null')
            page.wait_for_load_state('load')

            save_button = page.locator(
                "button[type='button']").filter(has_text='Save Configuration')
            expect(save_button).to_have_count(1)
            save_button.click()
            page.locator("#save_pivot_modal input[name='name']").fill(
                'Parametrized Pivot')
            page.locator("#save_pivot_modal button[type='submit']").click()
            page.wait_for_load_state('load')

            base_table = Table(base_table.id)
            self.assertEqual(len(base_table.pivots), 2)
            expect(page.locator("body")).not_to_contain_text(
                "Internal Server Error")
