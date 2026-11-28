from api.football import FootballApi
from etl import transform_json
from dotenv import load_dotenv
import streamlit as st

load_dotenv()

# Cache de 10 minutos para não estourar o limite de requisições da API
@st.cache_data(ttl=600, show_spinner=False)
def load_data():

    api = FootballApi()

    return {

       "brasileirao":
            transform_json.transform_bsa(
                api.get_competition_bsa()
            ),
        
        "classificacao":
            transform_json.transform_standings(
                api.get_standings()
            ),
        
        "partidas":

            transform_json.transform_matches(
                api.get_matches()
            ),

        "artilheiros":
            transform_json.transform_scorers(
                api.get_scorers()
            )
    }

if __name__ == "__main__":

    json = load_data()