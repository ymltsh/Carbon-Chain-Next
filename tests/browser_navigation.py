"""Open a feature through the actual grouped Settings navigation."""
async def open_setting(page,name):
    await page.get_by_role("button",name="设置",exact=True).click()
    hub=page.get_by_role("dialog",name="设置",exact=True)
    await hub.get_by_role("button",name=name,exact=True).click()
