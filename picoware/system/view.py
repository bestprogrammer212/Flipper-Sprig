import io
import traceback


class View:
    def __init__(self, name, run, start, stop):
        self.name = name
        self._run = run
        self._start = start
        self._stop = stop
        self.active = False
        self.should_stop = False

    def start(self, view_manager):
        self.should_stop = False
        if self._start:
            try:
                if self._start(view_manager):
                    self.active = True
                    return True
            except Exception as e:
                buf = io.StringIO()
                traceback.print_exception(e, file=buf)
                print(buf.getvalue())
                try:
                    view_manager.alert("View-Start FEHLER:\n%s" % repr(e), False)
                except Exception:
                    pass
                self.active = False
                return False
        return False

    def stop(self, view_manager):
        if self._stop:
            try:
                self._stop(view_manager)
            except Exception as e:
                print("Error stopping view:", e)
        self.active = False
        self.should_stop = True

    def run(self, view_manager):
        if self.should_stop:
            self.stop(view_manager)
            self.should_stop = False
        elif self._run and self.active:
            try:
                self._run(view_manager)
            except Exception as e:
                buf = io.StringIO()
                traceback.print_exception(e, file=buf)
                print(buf.getvalue())
                self.active = False
                self.should_stop = True
                try:
                    view_manager.alert("APP-FEHLER:\n%s\ns. REPL" % repr(e), False)
                except Exception:
                    pass
                view_manager.back()
