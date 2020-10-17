CREATE TABLE IF NOT EXISTS users (
  id INT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(30),
  email VARCHAR(40),
  method VARCHAR(30),
  photo_url VARCHAR(400),
  uid VARCHAR(400),
  token VARCHAR(1500),
  sign_up_date VARCHAR(30),
  sign_in_date VARCHAR(50)
);

CREATE TABLE IF NOT EXISTS competitions (
  id INT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(30),
  year INT,
  state VARCHAR(20),
  code VARCHAR(30),
  name_eus VARCHAR(100),
  tropela_url VARCHAR(500),
  updating BOOLEAN
);

CREATE TABLE IF NOT EXISTS leagues (
  id INT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(40),
  creation_date VARCHAR(40),
  last_sign_in_date VARCHAR(40)
);

CREATE TABLE IF NOT EXISTS questions (
  id INT PRIMARY KEY AUTO_INCREMENT,
  competition_id INT,
  question VARCHAR(100),
  answer_1 VARCHAR(100),
  answer_2 VARCHAR(100),
  answer_3 VARCHAR(100),
  state VARCHAR(20),
  answer INT,
  FOREIGN KEY (competition_id) REFERENCES competitions (id)
);

CREATE TABLE IF NOT EXISTS riders (
  id INT PRIMARY KEY AUTO_INCREMENT,
  competition_id INT,
  name VARCHAR(40),
  team VARCHAR(40),
  value FLOAT,
  points INT,
  ideal BOOLEAN,
  FOREIGN KEY (competition_id) REFERENCES competitions (id)
);

CREATE TABLE IF NOT EXISTS memberships (
  id INT PRIMARY KEY AUTO_INCREMENT,
  user_id INT,
  league_id INT,
  FOREIGN KEY (user_id) REFERENCES users (id),
  FOREIGN KEY (league_id) REFERENCES leagues (id)
);

CREATE TABLE IF NOT EXISTS points (
  id INT PRIMARY KEY AUTO_INCREMENT,
  rider_id INT,
  competition_id INT,
  stage INT,
  points INT,
  FOREIGN KEY (rider_id) REFERENCES riders (id),
  FOREIGN KEY (competition_id) REFERENCES competitions (id)
);

CREATE TABLE IF NOT EXISTS answers (
  id INT PRIMARY KEY AUTO_INCREMENT,
  user_id INT,
  question_id INT,
  competition_id INT,
  league_id INT,
  answer INT,
  FOREIGN KEY (user_id) REFERENCES users (id),
  FOREIGN KEY (question_id) REFERENCES questions (id),
  FOREIGN KEY (competition_id) REFERENCES competitions (id),
  FOREIGN KEY (league_id) REFERENCES leagues (id)
);

CREATE TABLE IF NOT EXISTS lineups (
  id INT PRIMARY KEY AUTO_INCREMENT,
  user_id INT,
  rider_id INT,
  competition_id INT,
  league_id INT,
  FOREIGN KEY (user_id) REFERENCES users (id),
  FOREIGN KEY (rider_id) REFERENCES riders (id),
  FOREIGN KEY (competition_id) REFERENCES competitions (id),
  FOREIGN KEY (league_id) REFERENCES leagues (id)
);
