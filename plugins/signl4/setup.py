from setuptools import setup

setup(
    name='alerta-signl4',
    version='0.1.0',
    description='Alerta plugin for SIGNL4 mobile alerting and response',
    url='https://github.com/alerta/alerta-contrib',
    license='MIT',
    py_modules=['alerta_signl4'],
    install_requires=['requests'],
    entry_points={'alerta.plugins': ['signl4 = alerta_signl4:Signl4']},
)
