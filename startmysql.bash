docker run -d \
  --name agent-bot-mysql \
  --restart unless-stopped \
  -e MYSQL_ROOT_PASSWORD=root \
  -e MYSQL_DATABASE=agent_bot \
  -p 3306:3306 \
  -v agent-bot-mysql-data:/var/lib/mysql \
  mysql:9.6.0
