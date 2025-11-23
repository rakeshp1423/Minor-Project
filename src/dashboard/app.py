from flask import Flask, render_template, jsonify, send_from_directory, request
import os
import yaml
import json
from datetime import datetime
import sys


# Configure Flask to use the dashboard templates/static directory
BASE_DIR = os.path.dirname(__file__)
TEMPLATE_DIR = os.path.join(BASE_DIR, 'templates')
STATIC_DIR = os.path.join(BASE_DIR, 'static')

app = Flask(
    __name__,
    template_folder=TEMPLATE_DIR,
    static_folder=STATIC_DIR,
)

# Ensure src directory is on sys.path so imports like `reporting` work when running this file directly
SRC_DIR = os.path.abspath(os.path.join(BASE_DIR, '..'))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

# Load configuration (resolve repo root reliably)
repo_root = os.path.abspath(os.path.join(BASE_DIR, '..', '..'))
config_path = os.path.join(repo_root, 'config', 'config.yaml')
if not os.path.exists(config_path):
    config_path = os.path.join('config', 'config.yaml')

with open(config_path, 'r', encoding='utf-8') as f:
    config = yaml.safe_load(f)

# Import reporting after adjusting sys.path so the package can be resolved
try:
    from reporting.report_generator import ReportGenerator
except Exception:
    # If import fails, raise a clear error when endpoint is used
    ReportGenerator = None


def _violations_path():
    output_path = config.get('global', {}).get('output_path', './reports')
    return os.path.join(output_path, 'violations.json')


@app.route('/')
def dashboard():
    return render_template('dashboard.html')


@app.route('/api/stats')
def get_stats():
    """Return lightweight aggregated status for the UI."""
    # Aggregate basic info from violations file and config
    stats = {
        'face_detected': None,
        'current_activity': 'Idle',
        'cheating_probability': 0,
        'last_alert': None,
        'total_violations': 0
    }

    vpath = _violations_path()
    if os.path.exists(vpath):
        try:
            with open(vpath, 'r', encoding='utf-8') as f:
                violations = json.load(f)
            stats['total_violations'] = len(violations)
            if violations:
                stats['last_alert'] = violations[-1].get('timestamp')
                stats['current_activity'] = violations[-1].get('type')
                # Compute cheating probability using configured severity levels
                sev_map = config.get('reporting', {}).get('severity_levels', {})
                if not sev_map:
                    # default mapping
                    sev_map = {'FACE_DISAPPEARED': 1, 'GAZE_AWAY': 2, 'MOUTH_MOVING': 3, 'MULTIPLE_FACES': 4, 'OBJECT_DETECTED': 5, 'AUDIO_DETECTED': 3}

                total_sev = 0
                for v in violations:
                    total_sev += sev_map.get(v.get('type'), 1)

                max_sev = max(sev_map.values()) if sev_map else 5
                # normalize to percentage (recent violations max severity -> 100%)
                if len(violations) > 0:
                    probability = int((total_sev / (len(violations) * max_sev)) * 100)
                    stats['cheating_probability'] = max(0, min(100, probability))
                else:
                    stats['cheating_probability'] = 0
        except Exception:
            pass

    return jsonify(stats)


@app.route('/api/violations')
def get_violations():
    vpath = _violations_path()
    if os.path.exists(vpath):
        try:
            with open(vpath, 'r', encoding='utf-8') as f:
                violations = json.load(f)
            return jsonify(violations)
        except Exception:
            return jsonify([])
    return jsonify([])


@app.route('/api/violations/clear', methods=['POST'])
def clear_violations():
    vpath = _violations_path()
    try:
        os.makedirs(os.path.dirname(vpath), exist_ok=True)
        with open(vpath, 'w', encoding='utf-8') as f:
            json.dump([], f)
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@app.route('/api/reports')
def list_reports():
    out_dir = config.get('reporting', {}).get('output_dir', './reports/generated')
    if not os.path.isabs(out_dir):
        out_dir = os.path.join(os.path.dirname(os.path.dirname(BASE_DIR)), out_dir)
    reports = []
    if os.path.exists(out_dir):
        for fn in sorted(os.listdir(out_dir), reverse=True):
            if fn.lower().endswith(('.pdf', '.html')):
                # expose a URL to fetch the report via Flask
                reports.append({'name': fn, 'url': f'/reports/{fn}'})
    return jsonify(reports)


@app.route('/api/generate_report', methods=['POST'])
def generate_report():
    """Generate a report from existing violations. Accepts optional JSON with student_info."""
    data = request.get_json(silent=True) or {}
    student_info = data.get('student_info') or {
        'id': 'STUDENT_DASH',
        'name': 'Dashboard Triggered',
        'exam': 'Unknown',
        'course': 'Unknown'
    }

    # Load violations
    vpath = _violations_path()
    violations = []
    if os.path.exists(vpath):
        try:
            with open(vpath, 'r', encoding='utf-8') as f:
                violations = json.load(f)
        except Exception:
            pass

    if ReportGenerator is None:
        return jsonify({'ok': False, 'error': 'ReportGenerator import failed'}), 500

    rg = ReportGenerator(config)
    # try PDF first, fallback to HTML
    try:
        output = rg.generate_report(student_info, violations, output_format='pdf')
        if output:
            # return served URL if inside output_dir
            out_dir = config.get('reporting', {}).get('output_dir', './reports/generated')
            filename = os.path.basename(output)
            return jsonify({'ok': True, 'report_path': output, 'report_url': f'/reports/{filename}'})
    except Exception as e:
        pdf_err = str(e)

    # Fallback to HTML
    try:
        output_html = rg.generate_report(student_info, violations, output_format='html')
        if output_html:
            filename = os.path.basename(output_html)
            return jsonify({'ok': True, 'report_path': output_html, 'report_url': f'/reports/{filename}', 'warning': 'PDF generation failed, generated HTML fallback', 'pdf_error': locals().get('pdf_err', '')})
    except Exception as e:
        return jsonify({'ok': False, 'error': f'Both PDF and HTML generation failed: {str(e)}', 'pdf_error': locals().get('pdf_err', '')}), 500

    return jsonify({'ok': False, 'error': 'Report generation failed'}), 500


@app.route('/reports/<path:filename>')
def serve_report(filename):
    out_dir = config.get('reporting', {}).get('output_dir', './reports/generated')
    if not os.path.isabs(out_dir):
        out_dir = os.path.join(os.path.dirname(os.path.dirname(BASE_DIR)), out_dir)
    if os.path.exists(os.path.join(out_dir, filename)):
        return send_from_directory(out_dir, filename, as_attachment=False)
    return jsonify({'error': 'file not found'}), 404


if __name__ == '__main__':
    # Run on 0.0.0.0 for access from other hosts if needed
    app.run(host='0.0.0.0', port=5000, debug=True)