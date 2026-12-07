from __future__ import annotations

from typing import TYPE_CHECKING

from django import forms

from django_app.models import Note

if TYPE_CHECKING:
    NoteModelForm = forms.ModelForm[Note]  # generic only for the type checker
else:
    NoteModelForm = forms.ModelForm


class NoteForm(NoteModelForm):
    class Meta:
        model = Note
        fields = ("title", "body")  # an explicit allowlist: owner and featured cannot be posted
