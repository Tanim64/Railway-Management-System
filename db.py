import os
import re

import mysql.connector
from dotenv import load_dotenv


load_dotenv()


DB_HOST = os.environ.get("MYSQL_HOST", "localhost")
DB_USER = os.environ.get("MYSQL_USER", "root")
DB_PASSWORD = os.environ.get("MYSQL_PASSWORD", "")
DB_NAME = os.environ.get("MYSQL_DATABASE", "railway_management")

if not re.fullmatch(r"[A-Za-z0-9_]+", DB_NAME):
    raise ValueError("MYSQL_DATABASE may contain only letters, numbers, and underscores")

def get_db_connection():
    # ১. প্রথমে ডাটাবেস ছাড়া কানেক্ট করে ডাটাবেস তৈরি করা
    try:
        conn = mysql.connector.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD
        )
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}`")
        conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        print("Error creating database:", e)

    # ২. এবার ডাটাবেসে কানেক্ট করা
    connection = mysql.connector.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME
    )
    
    # ৩. টেবিলগুলো অটোমেটিক তৈরি করা (যদি আগে থেকে না থাকে)
    cursor = connection.cursor()
    
    # টেবিল তৈরি করার কুয়েরি
    create_tables_query = """
    CREATE TABLE IF NOT EXISTS User (
        user_id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(50) UNIQUE NOT NULL,
        role VARCHAR(20) DEFAULT 'passenger'
    );
    CREATE TABLE IF NOT EXISTS Train (
        train_id INT AUTO_INCREMENT PRIMARY KEY,
        train_name VARCHAR(100) NOT NULL,
        train_number VARCHAR(20) UNIQUE NOT NULL
    );
    CREATE TABLE IF NOT EXISTS Schedule (
        schedule_id INT AUTO_INCREMENT PRIMARY KEY,
        train_id INT,
        departure_time TIME NOT NULL,
        FOREIGN KEY (train_id) REFERENCES Train(train_id)
    );
    CREATE TABLE IF NOT EXISTS Journey (
        journey_id INT AUTO_INCREMENT PRIMARY KEY,
        schedule_id INT,
        journey_date DATE NOT NULL,
        FOREIGN KEY (schedule_id) REFERENCES Schedule(schedule_id)
    );
    CREATE TABLE IF NOT EXISTS Seat (
        seat_id INT AUTO_INCREMENT PRIMARY KEY,
        train_id INT,
        seat_number VARCHAR(10) NOT NULL,
        is_booked BOOLEAN DEFAULT FALSE,
        FOREIGN KEY (train_id) REFERENCES Train(train_id)
    );
    CREATE TABLE IF NOT EXISTS Ticket (
        ticket_id INT AUTO_INCREMENT PRIMARY KEY,
        pnr VARCHAR(20) UNIQUE NOT NULL,
        journey_id INT,
        seat_id INT,
        passenger_name VARCHAR(100) NOT NULL,
        fare DECIMAL(10,2) NOT NULL,
        status VARCHAR(20) DEFAULT 'confirmed',
        FOREIGN KEY (journey_id) REFERENCES Journey(journey_id),
        FOREIGN KEY (seat_id) REFERENCES Seat(seat_id)
    );
    CREATE TABLE IF NOT EXISTS Payment (
        payment_id INT AUTO_INCREMENT PRIMARY KEY,
        ticket_id INT,
        amount DECIMAL(10,2) NOT NULL,
        method VARCHAR(20) NOT NULL,
        FOREIGN KEY (ticket_id) REFERENCES Ticket(ticket_id)
    );
    CREATE TABLE IF NOT EXISTS Cancellation (
        cancel_id INT AUTO_INCREMENT PRIMARY KEY,
        ticket_id INT,
        refund_amount DECIMAL(10,2),
        cancelled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (ticket_id) REFERENCES Ticket(ticket_id)
    );
    """
    
    try:
        # একাধিক কুয়েরি রান করার জন্য multi=True ব্যবহার করতে হয়
        for statement in create_tables_query.split(';'):
            if statement.strip():
                cursor.execute(statement)
        connection.commit()
    except Exception as e:
        print("Error creating tables:", e)
        
    cursor.close()
    
    return connection
