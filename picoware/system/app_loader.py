import os
import sys

APP_DIR = "apps"


class AppLoader:
    def __init__(self, view_manager):
        self.view_manager = view_manager
        self.loaded_apps = {}

    def list_apps(self):
        out = []
        try:
            for f in os.listdir(APP_DIR):
                if f.endswith(".py") and not f.startswith("_"):
                    out.append(f[:-3])
        except Exception as e:
            print("apps-list Fehler:", e)
        return sorted(out)

    def load_app(self, name):
        if name in self.loaded_apps:
            return self.loaded_apps[name]
        pkg = __import__("apps." + name)
        mod = getattr(pkg, name)
        self.loaded_apps[name] = mod
        return mod

    def app_info(self, name):
        try:
            mod = self.load_app(name)
            return getattr(mod, "TITLE", name), getattr(mod, "DESC", "")
        except Exception:
            import traceback

            traceback.print_exc()
            return name, "(ladefehler)"

    def open(self, name):
        from .view import View

        try:
            mod = self.load_app(name)
        except Exception:
            import traceback

            traceback.print_exc()
            self.view_manager.alert("LADEFEHLER:\n%s\ns. REPL" % name, False)
            return False
        view_name = "app:" + name
        old = self.view_manager.get_view(view_name)
        if old is not None:
            self.view_manager.remove(view_name)
        v = View(view_name, mod.run, mod.start, mod.stop)
        self.view_manager.add(v)
        print("starte App:", name)
        return self.view_manager.switch_to(view_name)
