from rest_framework import serializers
from .models import Produit

class ProduitSerializer(serializers.ModelSerializer):
    # 👇 On redéfinit le champ 'image' pour qu'il renvoie l'URL absolue
    image = serializers.SerializerMethodField()

    class Meta:
        model = Produit
        fields = ['id', 'nom', 'prix', 'description', 'image']

    # Cette méthode construit l'URL complète avec /media/
    def get_image(self, obj):
        if obj.image:
            # La requête est automatiquement passée par le contexte du sérialiseur
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.image.url)
            # Fallback : retourne le chemin relatif (mais mieux vaut avoir request)
            return obj.image.url
        return None