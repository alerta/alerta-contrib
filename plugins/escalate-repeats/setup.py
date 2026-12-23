from setuptools import setup

version = '1.0.0'

setup(
    name='alerta-escalate-repeats',
    version=version,
    description='Alerta plugin to raise the severity of alerts that keep repeating',
    url='https://github.com/alerta/alerta-contrib',
    license='MIT',
    author='Nick Satterly',
    author_email='nick.satterly@gmail.com',
    py_modules=['alerta_escalate_repeats'],
    install_requires=[],
    include_package_data=True,
    zip_safe=True,
    entry_points={
        'alerta.plugins': [
            'escalate_repeats = alerta_escalate_repeats:EscalateRepeats'
        ]
    }
)
