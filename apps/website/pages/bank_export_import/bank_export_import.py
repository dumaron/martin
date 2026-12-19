from pathlib import Path
from typing import TypedDict

from django import forms
from django.core.files.uploadedfile import UploadedFile
from django.shortcuts import redirect, render

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core.models import BankFileImport
from core.models.bank_file_import import BANK_EXPORTS

FILE_TYPE_BY_EXTENSION = {export.file_extension: file_type for file_type, export in BANK_EXPORTS.items()}

# I'm not happy with this approach, but it is a good compromise between creating a "proper" DB structure, which is
# overkill and unnecessarily complex for my needs, and hard-coding too much stuff. Here I inserted into code the IDs of
# the two bank accounts I have on the database. Given that I use a clone of production DB for local development, and
# that I don't change bank accounts often, I can rely on these values being stable enough.
# I hope to discover a more elegant solution with time.
FINECO_BANK_ACCOUNT_ID = 2
CREDEM_BANK_ACCOUNT_ID = 3

BANK_ACCOUNT_ID_BY_FILE_TYPE = {
	BankFileImport.FileType.FINECO_BANK_ACCOUNT_XLSX_EXPORT: FINECO_BANK_ACCOUNT_ID,
	BankFileImport.FileType.CREDEM_CSV_EXPORT: CREDEM_BANK_ACCOUNT_ID,
}


def detect_file_type(bank_file):
	return FILE_TYPE_BY_EXTENSION.get(Path(bank_file.name).suffix.lower())


class BankExportUpload(TypedDict):
	bank_file: UploadedFile


class BankFileImportForm(forms.Form):
	bank_file = forms.FileField()

	def clean_bank_file(self):
		bank_file = self.cleaned_data['bank_file']

		if detect_file_type(bank_file) is None:
			supported_exports = ' or a '.join(
				map(lambda export: f'{export.bank_name} {export.file_extension}', BANK_EXPORTS.values())
			)
			raise forms.ValidationError(f'Unsupported file extension. Upload a {supported_exports} export.')

		return bank_file

	@staticmethod
	def persist(upload: BankExportUpload) -> BankFileImport:
		file_type = detect_file_type(upload['bank_file'])

		return BankFileImport.objects.create(
			**upload, file_type=file_type, bank_account_id=BANK_ACCOUNT_ID_BY_FILE_TYPE[file_type]
		)


def _header():
	return page_header(
		'Import bank file',
		links=[
			connected('List', 'Bank imports', 'bank_file_import_list_page.main_render'),
			connected('List', 'Bank transactions', 'bank_transaction_list_page.main_render'),
		],
	)


page = Page(name='bank_export_import_page', base_route='pages/import-bank-export')


@page.main
def main_render(request):
	"""
	Page to allow importing bank exports from banks (Fineco, Credem)
	"""
	form = BankFileImportForm()
	return render(
		request, 'bank_export_import/bank_export_import.html', {'form': form, 'page_header': _header()}
	)


@page.action('import')
def import_bank_export(request):
	"""
	Form action to import personal bank export
	"""
	form = BankFileImportForm(request.POST, request.FILES)

	if form.is_valid():
		bank_file_import = BankFileImportForm.persist(form.cleaned_data)
		return redirect('bank_file_import_detail_page.main_render', bank_file_import_id=bank_file_import.id)
	else:
		return render(
			request, 'bank_export_import/bank_export_import.html', {'form': form, 'page_header': _header()}
		)
