CREATE TABLE IF NOT EXISTS users (
  id INT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(100),
  email VARCHAR(40),
  method VARCHAR(30),
  photo_url VARCHAR(400),
  uid VARCHAR(400),
  token VARCHAR(1500),
  sign_up_date VARCHAR(30),
  sign_in_date VARCHAR(50)
);

CREATE TABLE IF NOT EXISTS user_tokens (
  id INT PRIMARY KEY AUTO_INCREMENT,
  user_id INT,
  user_token VARCHAR(1500),
  last_used DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users (id)
);

CREATE TABLE IF NOT EXISTS leagues (
  id INT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(100) COLLATE utf8_bin,
  private BOOLEAN,
  password VARCHAR(1000),
  members INT,
  creation_date VARCHAR(40),
  last_sign_in_date VARCHAR(40)
);

CREATE TABLE IF NOT EXISTS user_memberships (
  id INT PRIMARY KEY AUTO_INCREMENT,
  user_id INT,
  league_id INT,
  FOREIGN KEY (user_id) REFERENCES users (id),
  FOREIGN KEY (league_id) REFERENCES leagues (id)
);

CREATE TABLE IF NOT EXISTS competitions (
  id INT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(100) COLLATE utf8_bin,
  year INT,
  state VARCHAR(20),
  code VARCHAR(30),
  number_of_stages INT,
  short_name VARCHAR(50),
  last_stage INT, -- the furthest with points: 0 with the final classifications, -1 with none
  logo_url VARCHAR(200),
  starts_at DATETIME NULL, -- UTC
  kind VARCHAR(20) NOT NULL DEFAULT 'GRAND_TOUR', -- a key of app/common/rules.py
  mountain_stages VARCHAR(100) NULL, -- "3,6,10". NULL: not known yet
  features VARCHAR(200) NULL, -- "QUESTIONS,CAPTAIN", from app/common/rules.py. NULL: the usual ones of its kind
  points_updated_at DATETIME NULL -- UTC
);

CREATE TABLE IF NOT EXISTS questions (
  id INT PRIMARY KEY AUTO_INCREMENT,
  competition_id INT,
  text VARCHAR(100),
  state VARCHAR(20),
  answer_id INT,
  FOREIGN KEY (competition_id) REFERENCES competitions (id)
);

CREATE TABLE IF NOT EXISTS answers (
  id INT PRIMARY KEY AUTO_INCREMENT,
  question_id INT,
  text VARCHAR(100),
  FOREIGN KEY (question_id) REFERENCES questions (id)
);

CREATE TABLE IF NOT EXISTS questions_poll (
  id INT PRIMARY KEY AUTO_INCREMENT,
  user_membership_id INT,
  question_id INT,
  competition_id INT,
  answer INT,
  FOREIGN KEY (user_membership_id) REFERENCES user_memberships (id),
  FOREIGN KEY (question_id) REFERENCES questions (id),
  FOREIGN KEY (competition_id) REFERENCES competitions (id)
);

CREATE TABLE IF NOT EXISTS rider_names (
  id INT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(100) COLLATE utf8_bin
);

CREATE TABLE IF NOT EXISTS riders (
  id INT PRIMARY KEY AUTO_INCREMENT,
  rider_name_id INT,
  link VARCHAR(100),
  img VARCHAR(300),
  country VARCHAR(50),
  cq_id INT UNIQUE, -- the number in CQ Ranking. NULL: the season tool hasn't found the rider yet
  FOREIGN KEY (rider_name_id) REFERENCES rider_names (id)
);

CREATE TABLE IF NOT EXISTS rider_name_synonyms (
  id INT PRIMARY KEY AUTO_INCREMENT,
  synonym VARCHAR(50) COLLATE utf8_bin,
  preferred_name_id INT,
  FOREIGN KEY (preferred_name_id) REFERENCES rider_names (id)
);

CREATE TABLE IF NOT EXISTS team_names (
  id INT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(100) COLLATE utf8_bin
);

CREATE TABLE IF NOT EXISTS teams (
  id INT PRIMARY KEY AUTO_INCREMENT,
  team_name_id INT,
  link VARCHAR(100),
  img VARCHAR(300),
  year INT,
  FOREIGN KEY (team_name_id) REFERENCES team_names (id)
);

CREATE TABLE IF NOT EXISTS team_name_synonyms (
  id INT PRIMARY KEY AUTO_INCREMENT,
  synonym VARCHAR(50) COLLATE utf8_bin,
  preferred_name_id INT,
  FOREIGN KEY (preferred_name_id) REFERENCES team_names (id)
);

CREATE TABLE IF NOT EXISTS rider_memberships (
  id INT PRIMARY KEY AUTO_INCREMENT,
  rider_id INT,
  team_id INT,
  competition_id INT,
  FOREIGN KEY (rider_id) REFERENCES riders (id),
  FOREIGN KEY (team_id) REFERENCES teams (id),
  FOREIGN KEY (competition_id) REFERENCES competitions (id)
);

CREATE TABLE IF NOT EXISTS rider_inscriptions (
  id INT PRIMARY KEY AUTO_INCREMENT,
  rider_membership_id INT,
  value FLOAT,
  points INT,
  ideal BOOLEAN,
  FOREIGN KEY (rider_membership_id) REFERENCES rider_memberships (id)
);

CREATE TABLE IF NOT EXISTS points (
  id INT PRIMARY KEY AUTO_INCREMENT,
  rider_inscription_id INT,
  stage INT,
  points INT,
  combative BOOLEAN NOT NULL DEFAULT FALSE, -- for the most combative rider of the stage
  FOREIGN KEY (rider_inscription_id) REFERENCES rider_inscriptions (id)
);

CREATE TABLE IF NOT EXISTS riders_poll (
  id INT PRIMARY KEY AUTO_INCREMENT,
  user_membership_id INT,
  competition_id INT,
  rider_inscription_id INT,
  captain BOOLEAN NOT NULL DEFAULT FALSE,
  FOREIGN KEY (user_membership_id) REFERENCES user_memberships (id),
  FOREIGN KEY (competition_id) REFERENCES competitions (id),
  FOREIGN KEY (rider_inscription_id) REFERENCES rider_inscriptions (id)
);

CREATE TABLE IF NOT EXISTS penalties (
  id INT PRIMARY KEY AUTO_INCREMENT,
  user_id INT,
  competition_id INT,
  league_id INT,
  points INT,
  FOREIGN KEY (user_id) REFERENCES users (id),
  FOREIGN KEY (league_id) REFERENCES leagues (id),
  FOREIGN KEY (competition_id) REFERENCES competitions (id)
);

-- PERF-009: Indexes for hot-path queries are created by
-- migrations/001_indexes.sql. MySQL does not support
-- `CREATE INDEX IF NOT EXISTS`, so a helper procedure in that file guards
-- each CREATE INDEX with an information_schema lookup. Fresh installs
-- should run the migration after this script:
--   mysql -u<user> -p <db> < migrations/001_indexes.sql
