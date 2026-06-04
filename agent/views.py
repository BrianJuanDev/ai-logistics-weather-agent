import os
from dotenv import load_file, load_dotenv
import requests
import json
from django.http import JsonResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
from openai import OpenAI

load_dotenv()

# ⚠️ En producción, usa variables de entorno (os.getenv)
OPENWEATHER_API_KEY = os.getenv('OPENWEATHER_API_KEY')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')

client = OpenAI(api_key=OPENAI_API_KEY)

class WeatherAgentAPI(APIView):
    # Restringir acceso solo a usuarios autenticados con JWT
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        current_user = request.user
        city = request.GET.get('city', 'Mendoza') # Ciudad por defecto
        
        # Obtener datos crudos del clima
        weather_url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={OPENWEATHER_API_KEY}&units=metric&lang=es"
        weather_res = requests.get(weather_url)
        
        if weather_res.status_code != 200:
            return Response({"error": "No se pudo obtener el clima para esa ciudad"}, status=400)
            
        weather_data = weather_res.json()
        temp = weather_data['main']['temp']
        description = weather_data['weather'][0]['description']
        wind_speed = weather_data['wind']['speed']
        
        # Construir el contexto para la IA
        contexto_clima = f"Ciudad: {city}. Temperatura: {temp}°C. Condición: {description}. Viento: {wind_speed} m/s."
        
        # Prompt del Sistema (Personalidad del Agente)
        system_prompt = """
        Eres un agente de IA experto en logística y control de transporte de carga.
        Recibirás datos climáticos de una ciudad. Tu objetivo es evaluar el riesgo para el transporte terrestre.
        Debes responder ESTRICTAMENTE con un objeto JSON que contenga las siguientes claves:
        - "nivel_alerta": (Opciones: "Verde", "Amarillo", "Rojo")
        - "impacto_operativo": (Breve descripción de cómo afecta a los fletes)
        - "recomendacion": (Qué acción debe tomar el despachante)
        """
        
        # Llamada a OpenAI para interpretar los datos
        try:
            response = client.chat.completions.create(
                model="gpt-3.5-turbo", # O gpt-4 si lo prefieres
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": contexto_clima}
                ],
                response_format={ "type": "json_object" } # Fuerza salida JSON
            )
            
            ai_analysis = json.loads(response.choices[0].message.content)
            
        except Exception as e:
            return Response({"error": f"Error comunicando con la IA: {str(e)}"}, status=500)
            
        # Devolver la respuesta consolidada al frontend
        return Response({
            "operador": current_user.username,
            "ciudad": city,
            "clima_actual": {
                "temperatura": temp,
                "descripcion": description.capitalize(),
                "viento": wind_speed
            },
            "analisis_agente": ai_analysis
        })