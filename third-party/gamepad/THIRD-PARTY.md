# Other people's parts

The start-up code and system library of `gamepad.exe` are from the [OpenIHU SDK](https://github.com/x119/OpenIHU):

MIT License

Copyright (c) 2026 X119 and OpenIHU contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

The driver `gamepad.dll` contains Rust's `core` and `compiler_builtins`, used here under the MIT licence:
the text above, with "Copyright (c) The Rust Project Contributors" (https://github.com/rust-lang/rust). Parts of `compiler_builtins` are from
LLVM's compiler-rt (University of Illinois/NCSA or MIT, Copyright (c) 2009-2016 by the contributors listed in its CREDITS.TXT) and from
musl by way of the crate `libm` (MIT, Copyright (c) 2018 Jorge Aparicio; Copyright (c) 2005-2020 Rich Felker, et al.).
