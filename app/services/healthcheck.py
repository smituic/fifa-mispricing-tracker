import httpx

from app.core.config import settings


async def ping_healthcheck(healthy: bool) -> None:
    """Tell Healthchecks.io how the cycle went. Never raises."""
    url = settings.HEALTHCHECK_PING_URL
    if not url:
        print("Healthcheck ping skipped: HEALTHCHECK_PING_URL is not set")
        return

    if not healthy:
        url = url.rstrip("/") + "/fail"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
        response.raise_for_status()

        # Healthchecks answers 200 even for a check that does not exist
        if response.text != "OK":
            print("⚠️  Healthcheck ping not accepted, check the ping URL")
            return
        print(f"Healthcheck ping sent: {'success' if healthy else 'fail'}")
    except Exception as e:
        # The URL is a secret and httpx errors include it, so log the type only
        print(f"⚠️  Healthcheck ping failed: {type(e).__name__}")
