import requests
import os

class FootballApi:

    def __init__(self):
        self.base_url = os.getenv("FOOTBALL_API_URL")
        token = os.getenv("FOOTBALL_API_TOKEN")

        if not self.base_url or not token:
            raise Exception(
                "Variáveis FOOTBALL_API_URL e FOOTBALL_API_TOKEN não configuradas.")

        self.headers = {"X-Auth-Token": token}

    def api_request(self, endpoint):

        url = self.base_url+endpoint

        try:
            response = requests.get(url=url, headers=self.headers, timeout=20)
        except requests.RequestException as e:
            raise Exception(f"Falha ao conectar na API ({endpoint}): {e}")

        if response.status_code == 200:
            return response.json()

        elif response.status_code == 429:
            raise Exception(
                f"""Limite da API atingido. {response.json().get("message", "")}""")

        else:
            raise Exception(
                f"Erro na API ({endpoint}): {response.status_code} - {response.text}")

    def get_competition_bsa(self):

        return self.api_request("competitions/BSA")

    def get_standings(self):

        return self.api_request("competitions/BSA/standings")

    def get_matches(self):

        return self.api_request("competitions/BSA/matches")

    def get_scorers(self):

        return self.api_request("competitions/BSA/scorers?limit=15")
