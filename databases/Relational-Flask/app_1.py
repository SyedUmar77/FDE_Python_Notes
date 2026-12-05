from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector

app = Flask(__name__)
CORS(app)

# Database Configuration
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'test'
}

# Connect to MySQL
def get_db_connection():
    return mysql.connector.connect(**db_config)

# 1️⃣ Get all employees
@app.route('/employees', methods=['GET'])
def get_employees():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM employees")
    employees = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(employees)

# 2️⃣ Get employee by ID
@app.route('/employees/<int:employee_id>', methods=['GET'])
def get_employee(employee_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM employees WHERE id = %s", (employee_id,))
    employee = cursor.fetchone()
    cursor.close()
    conn.close()
    if employee:
        return jsonify(employee)
    return jsonify({'error': 'Employee not found'}), 404

# 3️⃣ Add a new employee 
@app.route('/employees/add', methods=['POST'])
def add_employee():  # id is auto-incremented, so we don't need to provide it
    data = request.json
    name = data.get('name')
    salary = data.get('salary')
    if not name or not salary:
        return jsonify({'error': 'Name and Salary are required'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO employees (name, salary) VALUES (%s, %s)",
            (name, salary)
        )
        conn.commit()
        return jsonify({'message': 'Employee added successfully'}), 201
    except mysql.connector.Error as err:
        return jsonify({'error': str(err)}), 500
    finally:
        cursor.close()
        conn.close()

# 4️⃣ Update employee by ID  
@app.route('/employees/update/<int:employee_id>', methods=['PUT'])  # PUT - Update all fields, PATCH - Update specific fields
def update_employee(employee_id):
    data = request.json
    name = data.get('name')
    salary = data.get('salary')
    if not name or not salary:
        return jsonify({'error': 'Name and Salary are required'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM employees WHERE id = %s", (employee_id,))
    if not cursor.fetchone():
        return jsonify({'error': 'Employee not found'}), 404

    try:
        cursor.execute(
            "UPDATE employees SET name = %s, salary = %s WHERE id = %s",
            (name, salary, employee_id)
        )
        conn.commit()
        return jsonify({'message': 'Employee updated successfully'})
    except mysql.connector.Error as err:
        return jsonify({'error': str(err)}), 500
    finally:
        cursor.close()
        conn.close()

# 5️⃣ Delete employee by ID
@app.route('/employees/delete/<int:employee_id>', methods=['DELETE'])
def delete_employee(employee_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM employees WHERE id = %s", (employee_id,))
    if not cursor.fetchone():
        return jsonify({'error': 'Employee not found'}), 404

    try:
        cursor.execute("DELETE FROM employees WHERE id = %s", (employee_id,))
        conn.commit()
        return jsonify({'message': 'Employee deleted successfully'})
    except mysql.connector.Error as err:
        return jsonify({'error': str(err)}), 500
    finally:
        cursor.close()
        conn.close()

# 🔹 Simple Hello route
@app.route('/')
def index():
    return "Hello"

# Entry Point
if __name__ == '__main__':
    print("\nREGISTERED ROUTES:")
    print(app.url_map)
    app.run(host='0.0.0.0', port=5000, debug=True)