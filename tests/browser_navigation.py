"""Enter workspaces through their actual persistent application navigation."""
async def open_setting(page,name):
    link=page.get_by_role("navigation",name="应用导航").get_by_role("link",name=name,exact=True)
    if not await link.is_visible():
        await page.get_by_role("button",name="打开导航").click()
    await link.click()
    await page.locator("#workbench").wait_for(state="visible")

async def return_mail(page):
    await page.get_by_role("button",name="返回信箱",exact=True).click()
