// SPDX-License-Identifier: (Apache-2.0 OR MIT)

use crate::typeref::*;
use crate::unicode::*;
use ahash::CallHasher;
use associative_cache::replacement::RoundRobinReplacement;
use associative_cache::*;
use once_cell::unsync::OnceCell;
use std::os::raw::c_void;

#[repr(transparent)]
pub struct CachedKey {
    ptr: *mut c_void,
}

unsafe impl Send for CachedKey {}
unsafe impl Sync for CachedKey {}

impl CachedKey {
    pub fn new(ptr: *mut pyo3::ffi::PyObject) -> CachedKey {
        CachedKey {
            ptr: ptr as *mut c_void,
        }
    }

    /// Return a new reference to a `str` equal to `key`.
    ///
    /// Entries are found by a 64-bit hash of the key, and different keys can
    /// have the same hash. The cached `str` is used only if it is equal to
    /// `key`; otherwise a new `str` is created for this key and the cache is
    /// left unchanged (CVE-2026-111182).
    pub fn get(&mut self, key: &str) -> *mut pyo3::ffi::PyObject {
        let ptr = self.ptr as *mut pyo3::ffi::PyObject;
        if unlikely!(!str_equals(ptr, key)) {
            let pyob = unicode_from_str(key);
            hash_str(pyob);
            return pyob;
        }
        ffi!(Py_INCREF(ptr));
        ptr
    }
}

/// Whether the `str` object `op` holds exactly the UTF-8 bytes of `key`.
fn str_equals(op: *mut pyo3::ffi::PyObject, key: &str) -> bool {
    let mut size: pyo3::ffi::Py_ssize_t = 0;
    let data = read_utf8_from_str(op, &mut size);
    if unlikely!(data.is_null()) {
        // PyUnicode_AsUTF8AndSize() failed and set an exception; do not
        // leave it set, the caller creates a new str instead.
        ffi!(PyErr_Clear());
        return false;
    }
    unsafe { std::slice::from_raw_parts(data, size as usize) == key.as_bytes() }
}

impl Drop for CachedKey {
    fn drop(&mut self) {
        ffi!(Py_DECREF(self.ptr as *mut pyo3::ffi::PyObject));
    }
}

pub type KeyMap =
    AssociativeCache<u64, CachedKey, Capacity512, HashDirectMapped, RoundRobinReplacement>;

pub static mut KEY_MAP: OnceCell<KeyMap> = OnceCell::new();

pub fn cache_hash(key: &[u8]) -> u64 {
    <[u8]>::get_hash(&key, unsafe { &*HASH_BUILDER })
}
