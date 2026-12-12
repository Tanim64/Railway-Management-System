-- Railway Management System (Simplified 8 Tables)
CREATE DATABASE IF NOT EXISTS railway_management;
USE railway_management;

-- 1. User Table
CREATE TABLE IF NOT EXISTS User (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    role VARCHAR(20) DEFAULT 'passenger'
);

-- 2. Train Table
CREATE TABLE IF NOT EXISTS Train (
    train_id INT AUTO_INCREMENT PRIMARY KEY,
    train_name VARCHAR(100) NOT NULL,
    train_number VARCHAR(20) UNIQUE NOT NULL
);

-- 3. Schedule Table
CREATE TABLE IF NOT EXISTS Schedule (
    schedule_id INT AUTO_INCREMENT PRIMARY KEY,
    train_id INT,
    departure_time TIME NOT NULL,
    FOREIGN KEY (train_id) REFERENCES Train(train_id)
);

-- 4. Journey Table
CREATE TABLE IF NOT EXISTS Journey (
    journey_id INT AUTO_INCREMENT PRIMARY KEY,
    schedule_id INT,
    journey_date DATE NOT NULL,
    FOREIGN KEY (schedule_id) REFERENCES Schedule(schedule_id)
);

-- 5. Seat Table
CREATE TABLE IF NOT EXISTS Seat (
    seat_id INT AUTO_INCREMENT PRIMARY KEY,
    train_id INT,
    seat_number VARCHAR(10) NOT NULL,
    is_booked BOOLEAN DEFAULT FALSE,
    FOREIGN KEY (train_id) REFERENCES Train(train_id)
);

-- 6. Ticket Table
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

-- 7. Payment Table
CREATE TABLE IF NOT EXISTS Payment (
    payment_id INT AUTO_INCREMENT PRIMARY KEY,
    ticket_id INT,
    amount DECIMAL(10,2) NOT NULL,
    method VARCHAR(20) NOT NULL,
    FOREIGN KEY (ticket_id) REFERENCES Ticket(ticket_id)
);

-- 8. Cancellation Table
CREATE TABLE IF NOT EXISTS Cancellation (
    cancel_id INT AUTO_INCREMENT PRIMARY KEY,
    ticket_id INT,
    refund_amount DECIMAL(10,2),
    cancelled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (ticket_id) REFERENCES Ticket(ticket_id)
);