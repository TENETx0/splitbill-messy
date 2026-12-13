from functools import wraps

from fastapi import HTTPException
from fastapi.responses import JSONResponse


def swallow(fn):
    @wraps(fn)
    def inner(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except HTTPException:
            raise
        except LookupError:
            return JSONResponse(status_code=404, content={"detail": "group not found"})
        except (TypeError, ValueError):
            return JSONResponse(status_code=400, content={"detail": "bad request"})
        except Exception:
            return JSONResponse(status_code=500, content={"detail": "something broke"})

    return inner
