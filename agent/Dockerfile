FROM jenkins/agent:jdk21

USER root

RUN apt-get update && apt-get install -y python3 python3-pip python3-venv

USER jenkins

WORKDIR /home/jenkins/agent

ENTRYPOINT ["java","-jar","/usr/share/jenkins/agent.jar"]
