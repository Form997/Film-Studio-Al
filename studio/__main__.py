"""Run the local Studio app with its API routers attached."""
import uvicorn
from studio.api import app
from studio.asset_registry import router as asset_registry_router

# Attach owner-reviewed asset registry routes for the supported local launcher.
app.include_router(asset_registry_router)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=7860)
