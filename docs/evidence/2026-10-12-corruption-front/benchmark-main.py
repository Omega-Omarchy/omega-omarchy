import asyncio, json, traceback
from platform import window
import pygame
async def main():
    output = window.document.getElementById('corruption-render-report')
    if hasattr(window, 'omegaLoadingDismiss'): window.omegaLoadingDismiss()
    try:
        from corruption_benchmark import measure
        report = await measure(lambda line: setattr(output, 'textContent', line))
        output.textContent = 'COMPLETE\n' + json.dumps(report)
    except Exception: output.textContent = 'FAILED\n' + traceback.format_exc()
    while True: await asyncio.sleep(0.1)
asyncio.run(main())
