"""Tests for ASIO channel name queries on AsioSettings (issue #663)."""

import locale
from pathlib import Path
from types import SimpleNamespace

import pytest

import sounddevice as sd


def _make_fake_lib(input_names=None, output_names=None, error_code=0,
                   expose_asio=True, return_null=False):
    """Build a minimal fake PortAudio _lib object for ASIO channel name tests."""
    ffi = sd._ffi
    # Keep C strings alive for the lifetime of the fake library object.
    buffers = []

    def _make_getter(mapping):
        calls = []

        def getter(device, channel_index, name_ptr):
            calls.append((device, channel_index))
            if error_code < 0:
                return error_code
            if return_null:
                name_ptr[0] = ffi.NULL
                return 0
            raw = mapping[(device, channel_index)]
            buf = ffi.new('char[]', raw)
            buffers.append(buf)
            name_ptr[0] = buf
            return 0

        getter.calls = calls
        return getter

    err_buf = ffi.new('char[]', b'Invalid device')
    buffers.append(err_buf)

    attrs = {
        'paASIO': sd._lib.paASIO,
        'paNoError': sd._lib.paNoError,
        'paInvalidDevice': sd._lib.paInvalidDevice,
        'paUnanticipatedHostError': sd._lib.paUnanticipatedHostError,
        'Pa_GetErrorText': lambda _err: err_buf,
        '_buffers': buffers,
    }
    if expose_asio:
        attrs['PaAsio_GetInputChannelName'] = _make_getter(input_names or {})
        attrs['PaAsio_GetOutputChannelName'] = _make_getter(output_names or {})
    return SimpleNamespace(**attrs)


def test_cdef_declares_pa_asio_channel_name_functions():
    build_script = Path(__file__).resolve().parent.parent / 'sounddevice_build.py'
    source = build_script.read_text(encoding='utf-8')
    assert 'PaAsio_GetInputChannelName' in source
    assert 'PaAsio_GetOutputChannelName' in source


def test_get_input_channel_name_returns_hardware_label(monkeypatch):
    fake_lib = _make_fake_lib(input_names={(3, 0): b'MIC 1', (3, 1): b'MIC 2'})
    monkeypatch.setattr(sd, '_lib', fake_lib)

    assert hasattr(sd.AsioSettings, 'get_input_channel_name')
    assert sd.AsioSettings.get_input_channel_name(3, 0) == 'MIC 1'
    assert sd.AsioSettings.get_input_channel_name(3, 1) == 'MIC 2'
    assert fake_lib.PaAsio_GetInputChannelName.calls == [(3, 0), (3, 1)]


def test_get_output_channel_name_returns_hardware_label(monkeypatch):
    fake_lib = _make_fake_lib(
        output_names={(3, 0): b'MON L', (3, 1): b'MON R', (3, 2): b'VIRTUAL 1/2'}
    )
    monkeypatch.setattr(sd, '_lib', fake_lib)

    assert hasattr(sd.AsioSettings, 'get_output_channel_name')
    assert sd.AsioSettings.get_output_channel_name(3, 0) == 'MON L'
    assert sd.AsioSettings.get_output_channel_name(3, 2) == 'VIRTUAL 1/2'
    assert fake_lib.PaAsio_GetOutputChannelName.calls == [(3, 0), (3, 2)]


def test_get_input_and_output_channel_names_lists_all_channels(monkeypatch):
    fake_lib = _make_fake_lib(
        input_names={(3, 0): b'IN 1', (3, 1): b'IN 2'},
        output_names={
            (3, 0): b'MON L',
            (3, 1): b'MON R',
            (3, 2): b'HP L',
            (3, 3): b'HP R',
        },
    )
    monkeypatch.setattr(sd, '_lib', fake_lib)
    monkeypatch.setattr(
        sd,
        'query_devices',
        lambda device=None, kind=None: {
            'index': 3,
            'name': 'Universal Audio Apollo Solo',
            'hostapi': 2,
            'max_input_channels': 2 if device == 3 else 0,
            'max_output_channels': 4 if device == 3 else 0,
        },
    )

    assert hasattr(sd.AsioSettings, 'get_input_channel_names')
    assert hasattr(sd.AsioSettings, 'get_output_channel_names')
    assert sd.AsioSettings.get_input_channel_names(3) == ['IN 1', 'IN 2']
    assert sd.AsioSettings.get_output_channel_names(3) == [
        'MON L', 'MON R', 'HP L', 'HP R'
    ]
    assert sd.AsioSettings.get_input_channel_names(4) == []
    assert sd.AsioSettings.get_output_channel_names(4) == []


def test_get_channel_name_resolves_device_query_string(monkeypatch):
    fake_lib = _make_fake_lib(output_names={(7, 0): b'AUX1 L'})
    monkeypatch.setattr(sd, '_lib', fake_lib)
    resolved = []

    def fake_get_device_id(dev, kind, raise_on_error=False):
        resolved.append((dev, kind, raise_on_error))
        return 7

    monkeypatch.setattr(sd, '_get_device_id', fake_get_device_id)

    assert hasattr(sd.AsioSettings, 'get_output_channel_name')
    assert sd.AsioSettings.get_output_channel_name('Apollo', 0) == 'AUX1 L'
    assert resolved == [('Apollo', 'output', True)]
    assert fake_lib.PaAsio_GetOutputChannelName.calls == [(7, 0)]


def test_get_channel_name_falls_back_to_locale_encoding(monkeypatch):
    # Byte 0xe4 is invalid UTF-8 but valid in Latin-1 / CP1252 ('ä').
    fake_lib = _make_fake_lib(input_names={(3, 0): b'Kan\xe4le 1'})
    monkeypatch.setattr(sd, '_lib', fake_lib)
    monkeypatch.setattr(locale, 'getpreferredencoding', lambda: 'latin-1')

    assert hasattr(sd.AsioSettings, 'get_input_channel_name')
    assert sd.AsioSettings.get_input_channel_name(3, 0) == 'Kanäle 1'


def test_get_channel_name_handles_null_pointer_safely(monkeypatch):
    fake_lib = _make_fake_lib(return_null=True)
    monkeypatch.setattr(sd, '_lib', fake_lib)

    assert hasattr(sd.AsioSettings, 'get_input_channel_name')
    assert sd.AsioSettings.get_input_channel_name(3, 0) == ''


def test_get_channel_name_raises_portaudio_error_on_error_code(monkeypatch):
    fake_lib = _make_fake_lib(error_code=sd._lib.paInvalidDevice)
    monkeypatch.setattr(sd, '_lib', fake_lib)

    assert hasattr(sd.AsioSettings, 'get_input_channel_name')
    with pytest.raises(sd.PortAudioError):
        sd.AsioSettings.get_input_channel_name(99, 0)


def test_get_channel_name_raises_portaudio_error_when_asio_unavailable(monkeypatch):
    fake_lib = _make_fake_lib(expose_asio=False)
    monkeypatch.setattr(sd, '_lib', fake_lib)

    assert hasattr(sd.AsioSettings, 'get_input_channel_name')
    assert hasattr(sd.AsioSettings, 'get_output_channel_name')
    with pytest.raises(sd.PortAudioError, match='ASIO'):
        sd.AsioSettings.get_input_channel_name(0, 0)
    with pytest.raises(sd.PortAudioError, match='ASIO'):
        sd.AsioSettings.get_output_channel_name(0, 0)


def test_get_channel_name_rejects_invalid_channel_index(monkeypatch):
    fake_lib = _make_fake_lib(input_names={(3, 0): b'IN 1'})
    monkeypatch.setattr(sd, '_lib', fake_lib)

    assert hasattr(sd.AsioSettings, 'get_input_channel_name')
    with pytest.raises(TypeError):
        sd.AsioSettings.get_input_channel_name(3, True)
    with pytest.raises(TypeError):
        sd.AsioSettings.get_input_channel_name(3, '0')
    with pytest.raises(ValueError):
        sd.AsioSettings.get_input_channel_name(3, -1)
