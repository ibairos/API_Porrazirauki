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
  last_stage INT,
  updating BOOLEAN,
  logo_url VARCHAR(200)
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
  FOREIGN KEY (rider_inscription_id) REFERENCES rider_inscriptions (id)
);

CREATE TABLE IF NOT EXISTS riders_poll (
  id INT PRIMARY KEY AUTO_INCREMENT,
  user_membership_id INT,
  competition_id INT,
  rider_inscription_id INT,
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

-- PERF-009: Indexes for hot-path queries. Kept in sync with migrations/001_indexes.sql
-- so fresh installs get the same read performance as migrated prod DBs.
CREATE INDEX IF NOT EXISTS idx_users_uid                       ON users(uid);
CREATE INDEX IF NOT EXISTS idx_user_tokens_token               ON user_tokens(user_token);
CREATE INDEX IF NOT EXISTS idx_rider_names_name                ON rider_names(name);
CREATE INDEX IF NOT EXISTS idx_team_names_name                 ON team_names(name);
CREATE INDEX IF NOT EXISTS idx_rider_memberships_comp_rider    ON rider_memberships(competition_id, rider_id);
CREATE INDEX IF NOT EXISTS idx_rider_inscriptions_membership   ON rider_inscriptions(rider_membership_id);
CREATE INDEX IF NOT EXISTS idx_points_inscription_stage        ON points(rider_inscription_id, stage);
CREATE INDEX IF NOT EXISTS idx_riders_poll_membership_comp     ON riders_poll(user_membership_id, competition_id);
CREATE INDEX IF NOT EXISTS idx_riders_poll_inscription         ON riders_poll(rider_inscription_id);
CREATE INDEX IF NOT EXISTS idx_questions_poll_membership_comp  ON questions_poll(user_membership_id, competition_id);
CREATE INDEX IF NOT EXISTS idx_answers_question                ON answers(question_id);
CREATE INDEX IF NOT EXISTS idx_questions_competition           ON questions(competition_id);
CREATE INDEX IF NOT EXISTS idx_penalties_comp_league_user      ON penalties(competition_id, league_id, user_id);
CREATE INDEX IF NOT EXISTS idx_user_memberships_user_league    ON user_memberships(user_id, league_id);
CREATE INDEX IF NOT EXISTS idx_rider_name_synonyms_synonym     ON rider_name_synonyms(synonym);
CREATE INDEX IF NOT EXISTS idx_team_name_synonyms_synonym      ON team_name_synonyms(synonym);
