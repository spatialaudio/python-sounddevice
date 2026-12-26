.. currentmodule:: sounddevice

Usage
=====

First, import the module:

.. code:: python

   import sounddevice as sd

Playback
--------

Assuming you have a NumPy array named ``myarray`` holding audio data with a
sampling frequency of ``fs`` (in the most cases this will be 44100 or 48000
frames per second), you can play it back with `play()`:

.. code:: python

   sd.play(myarray, fs)

This function returns immediately but continues playing the audio signal in the
background.  You can stop playback with `stop()`:

.. code:: python

   sd.stop()

If you want to block the Python interpreter until playback is finished,
you can use `wait()`:

.. code:: python

   sd.wait()

If you know that you will use the same sampling frequency for a while, you can
set it as default using `default.samplerate`:

.. code:: python

   sd.default.samplerate = fs

After that, you can drop the *samplerate* argument:

.. code:: python

   sd.play(myarray)

.. note::

   If you don't specify the correct sampling frequency,
   the sound might be played back too slow or too fast!

Recording
---------

To record audio data from your sound device into a NumPy array,
you can use `rec()`:

.. code:: python

   duration = 10.5  # seconds
   myrecording = sd.rec(int(duration * fs), samplerate=fs, channels=2)

Again, for repeated use you can set defaults using `default`:

.. code:: python

   sd.default.samplerate = fs
   sd.default.channels = 2

After that, you can drop the additional arguments:

.. code:: python

   myrecording = sd.rec(int(duration * fs))

This function also returns immediately but continues recording in the background.
In the meantime, you can run other commands.
If you want to check if the recording is finished, you should use `wait()`:

.. code:: python

   sd.wait()

If the recording was already finished, this returns immediately;
if not, it waits and returns as soon as the recording is finished.

By default, the recorded array has the data type ``'float32'``
(see `default.dtype`), but this can be changed with the *dtype* argument:

.. code:: python

   myrecording = sd.rec(int(duration * fs), dtype='float64')

Simultaneous Playback and Recording
-----------------------------------

To play back an array and record at the same time, you can use `playrec()`:

.. code:: python

   myrecording = sd.playrec(myarray, fs, channels=2)

The number of output channels is obtained from ``myarray``,
but the number of input channels still has to be specified.

Again, default values can be used:

.. code:: python

   sd.default.samplerate = fs
   sd.default.channels = 2
   myrecording = sd.playrec(myarray)

In this case the number of output channels is still taken from ``myarray``
(which may or may not have 2 channels),
but the number of input channels is taken from `default.channels`.

Device Selection
----------------

In many cases, the default input/output device(s) will be the one(s) you want,
but it is of course possible to choose a different device.
Use `query_devices()` to get a list of supported devices.
The same list can be obtained from a terminal by typing the command ::

   python3 -m sounddevice

You can use the corresponding device ID to select a desired device by assigning
to `default.device` or by passing it as *device* argument to
`play()`, `Stream()` etc.

Instead of the numerical device ID, you can also use a space-separated list of
case-insensitive substrings of the device name
(and the host API name, if needed).
See `default.device` for details.

.. code:: python

   import sounddevice as sd
   sd.default.samplerate = 44100
   sd.default.device = 'digital output'
   sd.play(myarray)

Callback Streams
----------------

The aforementioned convenience functions `play()`, `rec()` and `playrec()`
(as well as the related functions `wait()`, `stop()`, `get_status()` and
`get_stream()`) are designed for small scripts and interactive use
(e.g. in a Jupyter_ notebook).
They are supposed to be simple and convenient,
but their use cases are quite limited.

If you need more control (e.g. continuous recording, realtime processing, ...),
you should use the lower-level "stream" classes
(e.g. `Stream`, `InputStream`, `RawInputStream`),
either with the "non-blocking" callback interface or with the "blocking"
`Stream.read()` and `Stream.write()` methods, see `Blocking Read/Write Streams`_.

Audio is processed in blocks of frames.  A frame contains one sample for
each channel.  For example, at a sampling frequency of 48000 frames per
second, 480 frames represent 10 milliseconds of audio, regardless of the
number of channels.

With the callback interface, you provide a callback function when opening
the stream.  PortAudio calls that function from a separate audio processing
thread.  The rest of your program can continue running while the stream
is active.  The callback always has to return in time for the next block,
so keep it short and avoid waiting for input, reading files or performing
other operations that can block.

The NumPy-based `Stream` callback receives:

* *indata*: the input audio as an array of shape ``(frames, channels)``.
* *outdata*: the output array that must be filled with audio samples in
  place (not replaced by assigning a new array to the local variable).
* *frames*: the number of frames in this block, which may vary when the
  stream uses the default blocksize of zero.
* *time*: timestamps associated with this block and the callback invocation.
* *status*: flags indicating events such as input overflow or output
  underflow.

See the `Stream` API reference for more details and callback restrictions.

As an example for the "non-blocking" interface,
the following code creates a `Stream` with a callback function
that obtains audio data from the input channels
and simply forwards everything to the output channels
(be careful with the output volume, because this might cause acoustic feedback
if your microphone is close to your loudspeakers):

.. code:: python

   import sounddevice as sd
   duration = 5.5  # seconds

   def callback(indata, outdata, frames, time, status):
       if status:
           print(status)
       outdata[:] = indata

   with sd.Stream(channels=2, callback=callback):
       sd.sleep(int(duration * 1000))

The same thing can be done with `RawStream`
(NumPy_ doesn't have to be installed):

.. code:: python

   import sounddevice as sd
   duration = 5.5  # seconds

   def callback(indata, outdata, frames, time, status):
       if status:
           print(status)
       outdata[:] = indata

   with sd.RawStream(channels=2, dtype='int24', callback=callback):
       sd.sleep(int(duration * 1000))

.. note:: We are using 24-bit samples here for no particular reason
   (just because we can).

You can of course extend the callback functions
to do arbitrarily more complicated stuff.
You can also use streams without inputs (e.g. `OutputStream`)
or streams without outputs (e.g. `InputStream`).

See :doc:`examples` for more examples.

Blocking Read/Write Streams
---------------------------

Instead of using a callback function,
you can also use the "blocking" methods `Stream.read()` and `Stream.write()`
(and of course the corresponding methods in `InputStream`, `OutputStream`,
`RawStream`, `RawInputStream` and `RawOutputStream`).

The difference is that the caller requests or supplies each block directly,
instead of having PortAudio call a function whenever audio is ready.
Do not supply a callback when opening a stream for blocking I/O.
If the requested frames are not yet available (or the output buffer does
not have enough room), the call waits for them.

For example, the following code records one second of mono audio in
100 blocks of 480 frames, assuming the default input device supports
the specified sample rate and channel count:

.. code:: python

   import numpy as np
   import sounddevice as sd

   samplerate = 48000
   block_frames = 480
   blocks = []
   had_overflow = False

   with sd.InputStream(samplerate=samplerate, channels=1,
                       dtype='float32') as stream:
       for _ in range(100):
           data, overflowed = stream.read(block_frames)
           blocks.append(data)
           had_overflow |= overflowed

   recording = np.concatenate(blocks, axis=0)
   print(recording.shape)  # (48000, 1)
   print("Input overflow:", had_overflow)

The :meth:`InputStream.read() <Stream.read>` method returns the recorded data and a flag
indicating whether incoming samples were lost.  The data can be processed
between reads, but taking too long may cause an overflow.

To play the recording, you can pass successive blocks to
:meth:`OutputStream.write() <Stream.write>`.  It waits until the supplied frames have been
consumed into the output stream and returns a flag indicating an
underflow.  Use a low output volume when playing recorded audio.

.. code:: python

   had_underflow = False
   with sd.OutputStream(samplerate=samplerate, channels=1,
                        dtype='float32') as stream:
       for start in range(0, len(recording), block_frames):
           had_underflow |= stream.write(recording[start:start + block_frames])

   print("Output underflow:", had_underflow)

Both examples use a context manager to start the stream on entry and
stop and close it on exit.  The read and write calls occur in the
calling thread, so there is no separate Python callback to manage.
The `Stream.read_available` and `Stream.write_available` properties
can be used to see how many frames can be read or written without
waiting.

Both interfaces process audio in blocks.  With the blocking interface, the
calling thread may spend time waiting in `Stream.read()` and `Stream.write()`
between blocks.  With the callback interface, PortAudio schedules audio
processing without blocking the rest of your program.  For a single
recording or playback, consider the convenience functions described
above instead.

.. _Jupyter: https://jupyter.org/
.. _NumPy: https://numpy.org/
