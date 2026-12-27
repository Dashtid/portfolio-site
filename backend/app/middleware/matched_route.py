"""
The route a request will reach, for middleware that runs before the router
"""

from fastapi.routing import RouteContext, iter_route_contexts
from starlette.routing import Match
from starlette.types import Scope


def matched_route(scope: Scope) -> RouteContext | None:
    """The route that will answer the request, or None when none matches fully.

    app.routes holds one entry per included router, and that entry has
    neither a path nor an endpoint. iter_route_contexts also yields the
    routes inside it, each with its full path, in the order the router tries
    them, so the first full match is the route that answers.

    Call it before the request is routed: routing into a Mount rewrites
    root_path in the scope, and the Mount no longer matches after that.
    """
    for route in iter_route_contexts(getattr(scope.get("app"), "routes", ())):
        match, _ = route.matches(scope)
        if match == Match.FULL:
            return route
    return None
