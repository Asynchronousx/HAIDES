"""The mark over a session, on a page of the fake app: the notice of a command from outside, told to the page as a push
would tell it (`state.driving`). The next push of the app takes it away again.
"""
import json                                                                  # a value written into a page script

NOTICE = {"command": "select", "caller": "a made-up script", "at": 1794990000}  # what came, and from whom
_TOLD = """(async (outside) => { const { getState, setState } = await import('./js/store.js');
  setState({...getState(), driving: {outside}}); return true; })(%s)"""       # as a push does


async def marked(page, shown: bool = True) -> None:
    """The mark shown, or taken away."""
    await page.eval(_TOLD % json.dumps(NOTICE if shown else None))
