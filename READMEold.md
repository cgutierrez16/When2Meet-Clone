##### 2. Compose the Homework container locally 

1. Navigate to the `Homework-3` directory of your <u>Personal Course Repository</u> (that's the one with the same name as your netID). 

2. Use `docker-compose` to host the web application locally by executing the following command from you terminal:

   ```bash
   docker-compose -f docker-compose.yml -p hw3-container up
   ```

3. Visit [http://0.0.0.0:8080](http://0.0.0.0:8080) to ensure the template is running.

4. Note that the Homework 3 [Dockerfile](Dockerfile-dev) will install some additional libraries above and beyond what were used in Homework 2. 
