import mimetypes

from django.apps import AppConfig

# Windows can report these types wrongly, and browsers then refuse to run the scripts.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")


class WebConfig(AppConfig):
    name = "web"
