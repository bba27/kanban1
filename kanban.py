from flask import Flask, render_template_string, request, jsonify
import sqlite3
import os
import sys
from datetime import datetime
from contextlib import closing
import webbrowser
import threading
import time

app = Flask(__name__)


def get_base_path():
    """Получаем базовый путь для EXE или скрипта"""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.abspath(__file__))


def get_db_path():
    return os.path.join(get_base_path(), 'kanban.db')


DB_PATH = get_db_path()


def init_db():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.cursor()
        cursor.execute('''CREATE TABLE IF NOT EXISTS tasks
                          (
                              id
                              INTEGER
                              PRIMARY
                              KEY
                              AUTOINCREMENT,
                              title
                              TEXT
                              NOT
                              NULL,
                              description
                              TEXT,
                              status
                              TEXT
                              NOT
                              NULL,
                              created_at
                              TEXT
                              NOT
                              NULL
                          )''')
        cursor.execute('''CREATE TABLE IF NOT EXISTS history
                          (
                              id
                              INTEGER
                              PRIMARY
                              KEY
                              AUTOINCREMENT,
                              time
                              TEXT
                              NOT
                              NULL,
                              action
                              TEXT
                              NOT
                              NULL
                          )''')
        conn.commit()


init_db()

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Kanban</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: Arial, sans-serif; background: #e0e0e0; padding: 20px; }
        .container { max-width: 1600px; margin: 0 auto; }
        .header { background: white; padding: 10px 15px; margin-bottom: 20px; border: 1px solid #aaa; display: flex; justify-content: space-between; }
        h1 { font-size: 1.5em; }
        .board { display: flex; gap: 15px; flex-wrap: wrap; }
        .column { flex: 1; min-width: 250px; background: #f5f5f5; border: 1px solid #aaa; padding: 10px; }
        .column.archive-column { background: #e8e0d0; }
        .column-header { display: flex; justify-content: space-between; margin-bottom: 10px; padding-bottom: 5px; border-bottom: 1px solid #aaa; }
        .add-btn { background: #fff; border: 1px solid #000; width: 25px; height: 25px; cursor: pointer; }
        .task-list { min-height: 200px; }
        .history-section { margin-top: 15px; padding-top: 10px; border-top: 2px dashed #999; }
        .history-header { color: #999; font-size: 12px; margin-bottom: 8px; }
        .history-list { min-height: 100px; max-height: 250px; overflow-y: auto; font-size: 11px; }
        .history-item { background: #f8f4ec; border: 1px solid #ccc; padding: 5px; margin-bottom: 5px; color: #666; }
        .task { background: white; border: 1px solid #aaa; padding: 8px; margin-bottom: 8px; position: relative; cursor: move; }
        .task-title { font-weight: bold; padding-right: 65px; }
        .task-desc { font-size: 11px; color: #333; }
        .task-date { font-size: 10px; color: #666; }
        .task-buttons { position: absolute; top: 5px; right: 5px; display: flex; gap: 3px; }
        .task-buttons button { background: white; border: 1px solid #999; width: 20px; height: 20px; cursor: pointer; font-size: 10px; }
        .modal { display: none; position: fixed; left: 0; top: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); }
        .modal-content { background: white; margin: 100px auto; padding: 20px; width: 350px; border: 1px solid #000; }
        .modal-content input, .modal-content textarea { width: 100%; padding: 8px; margin-bottom: 10px; }
        .modal-buttons { display: flex; gap: 10px; justify-content: flex-end; }
        .clear-history-btn { margin-left: 10px; padding: 2px 5px; font-size: 10px; background: #ccc; cursor: pointer; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>Kanban Board</h1>
            <div id="datetime"></div>
        </div>
        <div class="board">
            <div class="column todo" data-status="todo">
                <div class="column-header"><h2>To Do</h2><button class="add-btn" onclick="openModal('todo')">+</button></div>
                <div class="task-list" id="todo-list"></div>
            </div>
            <div class="column in-progress" data-status="in_progress">
                <div class="column-header"><h2>In Progress</h2><button class="add-btn" onclick="openModal('in_progress')">+</button></div>
                <div class="task-list" id="in_progress-list"></div>
            </div>
            <div class="column done" data-status="done">
                <div class="column-header"><h2>Done</h2><button class="add-btn" onclick="openModal('done')">+</button></div>
                <div class="task-list" id="done-list"></div>
            </div>
            <div class="column archive-column" data-status="archive">
                <div class="column-header"><h2>Archive</h2><button class="add-btn" onclick="openModal('archive')">+</button></div>
                <div class="task-list" id="archive-list"></div>
                <div class="history-section">
                    <div class="history-header">History <button class="clear-history-btn" onclick="clearHistory()">Clear</button></div>
                    <div class="history-list" id="history-list"></div>
                </div>
            </div>
        </div>
    </div>
    <div id="modal" class="modal">
        <div class="modal-content">
            <h3>New Task</h3>
            <input type="text" id="modalTitle" placeholder="Title">
            <textarea id="modalDesc" placeholder="Description"></textarea>
            <div class="modal-buttons">
                <button onclick="closeModal()">Cancel</button>
                <button onclick="saveTask()">Save</button>
            </div>
        </div>
    </div>
    <script>
        let dragged = null;
        let currentStatus = null;

        function updateDateTime() {
            const now = new Date();
            document.getElementById('datetime').innerHTML = now.toLocaleString('ru-RU');
        }
        updateDateTime();
        setInterval(updateDateTime, 1000);

        function openModal(status) { 
            currentStatus = status; 
            document.getElementById('modal').style.display = 'block'; 
            document.getElementById('modalTitle').value = '';
            document.getElementById('modalDesc').value = '';
        }

        function closeModal() { 
            document.getElementById('modal').style.display = 'none'; 
        }

        async function saveTask() {
            const title = document.getElementById('modalTitle').value.trim();
            if (!title) { alert('Enter title'); return; }
            await fetch('/api/tasks', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({title: title, description: document.getElementById('modalDesc').value, status: currentStatus})
            });
            closeModal();
            loadTasks();
            loadHistory();
        }

        async function loadTasks() {
            const res = await fetch('/api/tasks');
            const tasks = await res.json();
            document.getElementById('todo-list').innerHTML = '';
            document.getElementById('in_progress-list').innerHTML = '';
            document.getElementById('done-list').innerHTML = '';
            document.getElementById('archive-list').innerHTML = '';
            tasks.forEach(task => {
                const el = createTask(task);
                if (task.status === 'todo') document.getElementById('todo-list').appendChild(el);
                else if (task.status === 'in_progress') document.getElementById('in_progress-list').appendChild(el);
                else if (task.status === 'done') document.getElementById('done-list').appendChild(el);
                else if (task.status === 'archive') document.getElementById('archive-list').appendChild(el);
            });
        }

        async function loadHistory() {
            const res = await fetch('/api/history');
            const history = await res.json();
            const historyList = document.getElementById('history-list');
            historyList.innerHTML = '';
            history.slice().reverse().forEach(item => {
                const div = document.createElement('div');
                div.className = 'history-item';
                div.innerHTML = '<strong>' + escapeHtml(item.time) + '</strong> - ' + escapeHtml(item.action);
                historyList.appendChild(div);
            });
        }

        function createTask(task) {
            const div = document.createElement('div');
            div.className = 'task';
            div.setAttribute('data-id', task.id);
            div.setAttribute('draggable', 'true');

            let buttonsHtml = '';
            if (task.status === 'archive') {
                buttonsHtml = '<button onclick="restoreTask(' + task.id + ')">R</button><button onclick="deleteTask(' + task.id + ')">X</button>';
            } else {
                buttonsHtml = '<button onclick="editTask(' + task.id + ')">E</button><button onclick="archiveTask(' + task.id + ')">A</button><button onclick="deleteTask(' + task.id + ')">X</button>';
            }

            div.innerHTML = '<div class="task-title">' + escapeHtml(task.title) + '</div>' +
                           '<div class="task-desc">' + escapeHtml(task.description || '') + '</div>' +
                           '<div class="task-date">' + task.created_at + '</div>' +
                           '<div class="task-buttons">' + buttonsHtml + '</div>';
            div.addEventListener('dragstart', () => { dragged = div; });
            div.addEventListener('dragend', () => { dragged = null; });
            return div;
        }

        async function deleteTask(id) { 
            if (confirm('Delete task?')) { 
                await fetch('/api/tasks/' + id, {method: 'DELETE'}); 
                loadTasks(); 
                loadHistory();
            } 
        }

        async function editTask(id) { 
            const newTitle = prompt('New title:'); 
            if (newTitle && newTitle.trim()) { 
                await fetch('/api/tasks/' + id, {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({title: newTitle.trim()})}); 
                loadTasks(); 
                loadHistory();
            } 
        }

        async function archiveTask(id) {
            if (confirm('Move to archive?')) {
                await fetch('/api/tasks/' + id, {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({status: 'archive'})}); 
                loadTasks();
                loadHistory();
            }
        }

        async function restoreTask(id) {
            if (confirm('Restore to To Do?')) {
                await fetch('/api/tasks/' + id, {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({status: 'todo'})}); 
                loadTasks();
                loadHistory();
            }
        }

        async function clearHistory() {
            if (confirm('Clear history?')) {
                await fetch('/api/history', {method: 'DELETE'});
                loadHistory();
            }
        }

        document.querySelectorAll('.task-list').forEach(list => {
            list.addEventListener('dragover', (e) => e.preventDefault());
            list.addEventListener('drop', async (e) => {
                e.preventDefault();
                if (!dragged) return;
                const id = parseInt(dragged.getAttribute('data-id'));
                const newStatus = list.parentElement.getAttribute('data-status');
                await fetch('/api/tasks/' + id, {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({status: newStatus})});
                loadTasks();
                loadHistory();
            });
        });

        function escapeHtml(text) { 
            if (!text) return '';
            const div = document.createElement('div'); 
            div.textContent = text; 
            return div.innerHTML; 
        }

        window.onclick = function(event) { 
            if (event.target === document.getElementById('modal')) closeModal(); 
        }

        loadTasks();
        loadHistory();
    </script>
</body>
</html>
'''


def get_tasks_from_db():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, description, status, created_at FROM tasks ORDER BY id")
        return [dict(row) for row in cursor.fetchall()]


def add_task_to_db(title, description, status):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.cursor()
        created_at = datetime.now().strftime('%d.%m.%Y %H:%M')
        cursor.execute("INSERT INTO tasks (title, description, status, created_at) VALUES (?, ?, ?, ?)",
                       (title, description, status, created_at))
        conn.commit()
        return cursor.lastrowid


def update_task_status_in_db(task_id, new_status):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE tasks SET status = ? WHERE id = ?", (new_status, task_id))
        conn.commit()
        return cursor.rowcount > 0


def update_task_title_in_db(task_id, new_title):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE tasks SET title = ? WHERE id = ?", (new_title, task_id))
        conn.commit()
        return cursor.rowcount > 0


def delete_task_from_db(task_id):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
        return cursor.rowcount > 0


def get_task_by_id(task_id):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, status FROM tasks WHERE id = ?", (task_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def get_history_from_db(limit=100):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT time, action FROM history ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(row) for row in cursor.fetchall()]


def add_history_to_db(action):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.cursor()
        time_str = datetime.now().strftime('%d.%m.%Y %H:%M:%S')
        cursor.execute("INSERT INTO history (time, action) VALUES (?, ?)", (time_str, action))
        conn.commit()
        cursor.execute("SELECT COUNT(*) FROM history")
        count = cursor.fetchone()[0]
        if count > 1000:
            cursor.execute("DELETE FROM history WHERE id IN (SELECT id FROM history ORDER BY id LIMIT ?)",
                           (count - 1000,))
            conn.commit()


def clear_history_in_db():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM history")
        conn.commit()


@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route('/api/tasks', methods=['GET'])
def get_tasks():
    return jsonify(get_tasks_from_db())


@app.route('/api/history', methods=['GET'])
def get_history():
    return jsonify(get_history_from_db())


@app.route('/api/history', methods=['DELETE'])
def clear_history():
    clear_history_in_db()
    add_history_to_db("History cleared")
    return jsonify({'result': 'ok'})


@app.route('/api/tasks', methods=['POST'])
def add_task():
    data = request.json
    task_id = add_task_to_db(data['title'], data.get('description', ''), data['status'])
    add_history_to_db(f"Task created: '{data['title']}' in {data['status']}")
    return jsonify({'id': task_id, 'result': 'ok'}), 201


@app.route('/api/tasks/<int:task_id>', methods=['PUT'])
def update_task(task_id):
    data = request.json
    task = get_task_by_id(task_id)
    if not task:
        return jsonify({'error': 'Not found'}), 404
    if 'status' in data:
        old_status = task['status']
        update_task_status_in_db(task_id, data['status'])
        add_history_to_db(f"Task '{task['title']}' moved from {old_status} to {data['status']}")
    if 'title' in data:
        old_title = task['title']
        update_task_title_in_db(task_id, data['title'])
        add_history_to_db(f"Task renamed: '{old_title}' -> '{data['title']}'")
    return jsonify({'result': 'ok'})


@app.route('/api/tasks/<int:task_id>', methods=['DELETE'])
def delete_task(task_id):
    task = get_task_by_id(task_id)
    if task:
        delete_task_from_db(task_id)
        add_history_to_db(f"Task deleted: '{task['title']}'")
    return jsonify({'result': 'ok'})


if __name__ == '__main__':
    port = 5000


    def open_browser():
        time.sleep(2)
        webbrowser.open(f'http://localhost:{port}')


    threading.Thread(target=open_browser, daemon=True).start()

    print(f"\n{'=' * 50}")
    print(f"Kanban запущен!")
    print(f"Открыть: http://localhost:{port}")
    print(f"База данных: {DB_PATH}")
    print(f"Для остановки нажмите Ctrl+C")
    print(f"{'=' * 50}\n")

    app.run(debug=False, port=port, host='127.0.0.1')