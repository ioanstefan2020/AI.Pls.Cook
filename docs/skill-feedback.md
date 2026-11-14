# Skill and agent feedback
(one line each: skill | problem | fix idea)

## Applied
smoke (tools/smoke.py) | clean clone uses PORT=3001 -> DB 54001, clashes with the running local db and leaves clone-db-1 running (a failed first run leaves a container without port binding that the next run reuses) | stop local db first, and have smoke run 'docker compose down -v' in the clone on exit, or use a spare PORT
