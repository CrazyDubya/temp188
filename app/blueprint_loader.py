"""
Register blueprints whose modules may not be in this checkout.

Several blueprints that app_unified.py registers (eternalvoice, video_chat,
billing, turing_chat) are not in the repository, and resume_marketplace
depends on modules (resume_models, secure_storage, email_service) that are not
here either. Importing them unconditionally made the app crash at startup.

``load_optional`` skips a blueprint only when the missing module is part of the
local ``blueprints`` package. A missing third-party library, or any other
error inside a module that *is* present, still raises, so real bugs aren't
hidden behind a log line.
"""
import importlib
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

PACKAGE = "blueprints"


@dataclass
class BlueprintSpec:
    module: str                      # module inside the blueprints package
    attr: str                        # Blueprint object's name in that module
    url_prefix: Optional[str] = None


@dataclass
class LoadReport:
    registered: List[str] = field(default_factory=list)
    skipped: Dict[str, str] = field(default_factory=dict)   # module -> missing module
    modules: Dict[str, object] = field(default_factory=dict)


def _missing_local_module(error: ModuleNotFoundError, package: str) -> bool:
    name = error.name or ""
    return name == package or name.startswith(package + ".")


def load_optional(app, specs, package: str = PACKAGE) -> LoadReport:
    """Import and register each spec; skip ones whose local modules are absent."""
    report = LoadReport()
    for spec in specs:
        qualified = f"{package}.{spec.module}"
        try:
            module = importlib.import_module(qualified)
        except ModuleNotFoundError as error:
            if not _missing_local_module(error, package):
                raise
            report.skipped[spec.module] = error.name
            logger.warning("Blueprint %s not registered: module %s is not in this checkout",
                           spec.module, error.name)
            continue
        blueprint = getattr(module, spec.attr)
        if spec.url_prefix is None:
            app.register_blueprint(blueprint)
        else:
            app.register_blueprint(blueprint, url_prefix=spec.url_prefix)
        report.registered.append(spec.module)
        report.modules[spec.module] = module
    return report
