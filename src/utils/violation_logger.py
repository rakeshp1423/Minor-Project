import os
import json
from datetime import datetime


class ViolationLogger:
    def __init__(self, config):
        output_path = config.get('global', {}).get('output_path', './reports')
        os.makedirs(output_path, exist_ok=True)
        self.log_file = os.path.join(output_path, "violations.json")
        self.violations = []
        # max stored violations to prevent unbounded growth (default 500)
        self.max_entries = config.get('reporting', {}).get('max_violations', 500)
        # load existing violations if present (and trim to max)
        if os.path.exists(self.log_file):
            try:
                with open(self.log_file, 'r', encoding='utf-8') as f:
                    self.violations = json.load(f) or []
            except Exception:
                self.violations = []
            if len(self.violations) > self.max_entries:
                self.violations = self.violations[-self.max_entries:]
                self._save_to_file()

    def log_violation(self, violation_type, timestamp=None, metadata=None):
        """Logs a violation with timestamp and metadata. Enforces max entries."""
        # Normalize timestamp format to match other parts of repo
        ts = timestamp or datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        entry = {
            'type': violation_type,
            'timestamp': ts,
            'metadata': metadata or {}
        }
        self.violations.append(entry)

        # Trim to most recent entries
        if len(self.violations) > self.max_entries:
            self.violations = self.violations[-self.max_entries:]

        self._save_to_file()

    def _save_to_file(self):
        """Saves violations to JSON file"""
        try:
            with open(self.log_file, 'w', encoding='utf-8') as f:
                json.dump(self.violations, f, indent=2)
        except Exception:
            # Best-effort: ignore write failures but keep in-memory state
            pass

    def get_violations(self):
        """Returns all logged violations"""
        return self.violations