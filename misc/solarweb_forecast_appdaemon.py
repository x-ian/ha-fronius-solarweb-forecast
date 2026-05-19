from datetime import datetime, timedelta
import json

import appdaemon.plugins.hass.hassapi as hass
import pytz
import requests


class SolarwebForecast(hass.Hass):
    def initialize(self):
        self.log("SolarwebForecast from AppDaemon")
        self.log("You are now ready to run SolarwebForecast!")
        self.adapi = self.get_ad_api()
        self.run_at(self.fetch_forecast, "04:00:00")

    def fetch_forecast(self):
        # Example invocation
        result = self.fetch_solarweb_forecast(
            "<change em>",
            "<change em>",
            "<change em>",
            "<change em>",
            "<change em>",
        )
        self.set_state("sensor.fronius_solarweb_forecast_today_2", state=result[0])
        self.set_state("sensor.fronius_solarweb_forecast_tomorrow_2", state=result[1])
        self.log(result[0])
        self.log(result[1])

    def fetch_solarweb_forecast(self, mail, password, solarweb_pv_id, access_key_id, access_key_value):
        token = ""
        data = json.dumps({"userId": mail, "password": password})
        headers = {"AccessKeyId": access_key_id, "AccessKeyValue": access_key_value, "Content-Type": "application/json"}
        url = "https://swqapi.solarweb.com/iam/jwt"
        response = requests.post(url, headers=headers, data=data)
        if response.status_code == 200:
            result = response.json()
            token = result.get("jwtToken", "")
        else:
            print(f"Request failed with status code {response.status_code}")
            print(response.text)
            return None
        HEADERS = {
            "AccessKeyId": access_key_id,
            "AccessKeyValue": access_key_value,
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        }
        uhrzeitvon = "00:00:00"
        now = datetime.now(pytz.UTC)

        datum = now.strftime("%Y-%m-%d")
        URL = (
            f"https://swqapi.solarweb.com/pvsystems/{solarweb_pv_id}/weather/energyforecast"
            f"?from={datum}T{uhrzeitvon}Z&to={datum}T23:59:59Z&timezone=local"
        )
        forecast_kwh_today = self.process_forecast_data(URL, HEADERS)
        datum = (now + timedelta(days=1)).strftime("%Y-%m-%d")
        URL = (
            f"https://swqapi.solarweb.com/pvsystems/{solarweb_pv_id}/weather/energyforecast"
            f"?from={datum}T{uhrzeitvon}Z&to={datum}T23:59:59Z&timezone=local"
        )
        forecast_kwh_tomorrow = self.process_forecast_data(URL, HEADERS)

        return [forecast_kwh_today, forecast_kwh_tomorrow]

    def process_forecast_data(self, url, headers):
        try:
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()
            forecast_data = data.get("data", [])

            if forecast_data:
                sum_value = sum(point["channels"][0]["value"] for point in forecast_data)
                forecast_kwh = round(sum_value / 1000, 2)
                return forecast_kwh
            print("Solarweb Forecast konnte nicht abgefragt werden - Keine Daten vorhanden")
            return None

        except requests.exceptions.RequestException as e:
            print("Solarweb Forecast konnte nicht abgefragt werden - Kein Premiumaccount")
            print(f"Error: {e}")
            return None
