from django.forms import ModelForm
from django.contrib.auth.forms import UserCreationForm  
from .models import Room, User
from django import forms
from PIL import Image

class MyUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ['email', 'username', 'password1', 'password2']


class RoomForm(ModelForm):
    class Meta:
        model = Room
        fields = '__all__'
        exclude = ['host', 'participants']


class UserForm(forms.ModelForm):
    avatar_upload = forms.ImageField(required=False, label='Profile Picture')
    
    class Meta:
        model = User
        fields = ['username', 'email', 'bio', 'avatar_upload']
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].widget.attrs['readonly'] = True
        self.fields['email'].help_text = 'Email cannot be changed'
        self.fields['bio'].required = False
    
    def clean_avatar_upload(self):
        file = self.cleaned_data.get('avatar_upload')
        if file:
            try:
                file.seek(0)
                self.instance.set_avatar(file)
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
                raise forms.ValidationError('That picture could not be read. Try a JPG or PNG.')
        return file
