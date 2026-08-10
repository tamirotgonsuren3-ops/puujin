# Copyright 2014 (C) Rich Wareham <rich.cusf@richwareham.com>
#
# This file is part of Skystream.
#
# Skystream is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Skystream is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Skystream.  If not, see <http://www.gnu.org/licenses/>.
"""
Command-line manager for API webapp

"""
import os
import sys
from flask import send_file, send_from_directory, redirect, url_for
from .api import app


def setup_routes():
    if 'SKYSTREAM_SETTINGS' in os.environ:
        app.config.from_envvar('SKYSTREAM_SETTINGS')

    app.config.setdefault('UI_DIR', os.path.join(os.path.dirname(__file__), '..', 'ui'))

    ui_dir = app.config.get('UI_DIR')
    if ui_dir is not None:
        @app.route('/ui/<path:path>')
        def send_ui(path):
            return send_from_directory(ui_dir, path)

        @app.route('/ui/')
        def send_index():
            return send_file(os.path.join(ui_dir, 'index.html'))

        @app.route('/')
        def send_ui_redirect():
            return redirect(url_for('send_index'))


def main():
    setup_routes()

    port = int(os.environ.get('PORT', 5000))
    debug = '--debug' in sys.argv

    # Support --port argument
    for i, arg in enumerate(sys.argv):
        if arg == '--port' and i + 1 < len(sys.argv):
            port = int(sys.argv[i + 1])

    app.run(host='0.0.0.0', port=port, debug=debug)


if __name__ == '__main__':
    main()
