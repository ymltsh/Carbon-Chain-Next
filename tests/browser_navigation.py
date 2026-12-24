"""Enter the separate control console through the real, explicit surface switch."""
from playwright.async_api import expect

async def open_setting(page,name):
    # A communication page contains no application management navigation.
    if await page.locator(".mail-header").count():
        await page.get_by_role("link",name="控制台",exact=True).click()
        await expect(page.locator(".console-header")).to_be_visible()
    link=page.get_by_role("navigation",name="应用导航").get_by_role("link",name=name,exact=True)
    if not await link.is_visible():
        await page.get_by_role("button",name="打开导航").click()
    await link.click()
    await page.locator("#workbench").wait_for(state="visible")

async def return_mail(page):
    await page.get_by_role("button",name="返回信箱",exact=True).click()
    await expect(page.locator(".mail-header")).to_be_visible()
    await expect(page.get_by_role("navigation",name="应用导航")).to_have_count(0)
