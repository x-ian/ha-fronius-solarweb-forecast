from datetime import datetime, timedelta
import json

import appdaemon.plugins.hass.hassapi as hass
import pytz
import requests


class FroniusSolarwebForecast(hass.Hass):
    def initialize(self):
        self.log(f"Fronius Solarweb Forecast initializing for account {self.args['mail']}")
        self.adapi = self.get_ad_api()
        # self.run_daily(self.fetch_forecast, "06:00:00")
        # self.run_in(self.fetch_forecast, 12)
        self.fetch_forecast(datetime.now())
        self.run_every(self.fetch_forecast, datetime.now(), 1800)  # run every 30 mins

    def fetch_forecast(self, cb_args):
        # Example invocation
        result = self.fetch_solarweb_forecast(
            self.args["mail"],
            self.args["password"],
            self.args["solarweb_pv_id"],
            self.args["access_key_id"],
            self.args["access_key_value"],
        )
        if result is not None:
            self.set_state("sensor.fronius_solarweb_forecast_today", state=result[0])
            self.set_state("sensor.fronius_solarweb_forecast_tomorrow", state=result[1])
            self.set_state("sensor.fronius_solarweb_forecast_today_remaining", state=result[2])
            self.set_state("sensor.fronius_solarweb_forecast_in_2_days", state=result[3])
        else:
            self.log("Unable to retrieve forecast")

    def fetch_solarweb_forecast(self, mail, password, solarweb_pv_id, access_key_id, access_key_value):

        # return

        token = ""
        data = json.dumps({"userId": mail, "password": password})
        headers = {"AccessKeyId": access_key_id, "AccessKeyValue": access_key_value, "Content-Type": "application/json"}
        url = "https://swqapi.solarweb.com/iam/jwt"
        response = requests.post(url, headers=headers, data=data)
        if response.status_code == 200:
            result = response.json()
            token = result.get("jwtToken", "")
        else:
            self.log(f"Request failed with status code {response.status_code}")
            self.log(response.text)
            return None
        HEADERS = {
            "AccessKeyId": access_key_id,
            "AccessKeyValue": access_key_value,
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        }
        uhrzeitvon = "00:00:00"
        now = datetime.now(pytz.UTC)

        # full forecast today
        datum = now.strftime("%Y-%m-%d")
        URL = (
            f"https://swqapi.solarweb.com/pvsystems/{solarweb_pv_id}/weather/energyforecast"
            f"?from={datum}T{uhrzeitvon}Z&to={datum}T23:59:59Z&timezone=local"
        )
        forecast_kwh_today = self.process_forecast_data(URL, HEADERS)
        # remaining forecast today
        current_time = datetime.now(pytz.UTC).strftime("%H:%M:%S")
        URL = (
            f"https://swqapi.solarweb.com/pvsystems/{solarweb_pv_id}/weather/energyforecast"
            f"?from={datum}T{current_time}Z&to={datum}T23:59:59Z&timezone=local"
        )
        # self.log(URL)
        forecast_kwh_remaining_today = self.process_forecast_data(URL, HEADERS)

        # forecast tomorrow
        datum = (now + timedelta(days=1)).strftime("%Y-%m-%d")
        URL = (
            f"https://swqapi.solarweb.com/pvsystems/{solarweb_pv_id}/weather/energyforecast"
            f"?from={datum}T{uhrzeitvon}Z&to={datum}T23:59:59Z&timezone=local"
        )
        forecast_kwh_tomorrow = self.process_forecast_data(URL, HEADERS)

        # forecast 2 days ahead
        datum = (now + timedelta(days=2)).strftime("%Y-%m-%d")
        URL = (
            f"https://swqapi.solarweb.com/pvsystems/{solarweb_pv_id}/weather/energyforecast"
            f"?from={datum}T{uhrzeitvon}Z&to={datum}T23:59:59Z&timezone=local"
        )
        forecast_kwh_2_days_ahead = self.process_forecast_data(URL, HEADERS)

        return [forecast_kwh_today, forecast_kwh_tomorrow, forecast_kwh_remaining_today, forecast_kwh_2_days_ahead]

    def process_forecast_data(self, url, headers):
        try:
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()
            forecast_data = data.get("data", [])
            # self.log(forecast_data)
            if forecast_data:
                sum_value = sum(point["channels"][0]["value"] for point in forecast_data)
                forecast_kwh = round(sum_value / 1000, 2)
                # print(forecast_data)
                return forecast_kwh
            self.log("Unable to fetch Solarweb Forecast - No data available")
            return None

        except requests.exceptions.RequestException as e:
            self.log("Unable to fetch Solarweb Forecast - No premium account")
            self.log(f"Error: {e}")
            return None
