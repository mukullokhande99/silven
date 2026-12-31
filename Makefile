# SPDX-License-Identifier: Apache-2.0
CXX ?= c++
CXXFLAGS ?= -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror
CPPFLAGS += -Icompiler
BUILD := build

.PHONY: all test clean
all: $(BUILD)/silvenc

$(BUILD):
	mkdir -p $@

$(BUILD)/silvenc: compiler/main.cpp compiler/lexer.cpp compiler/lexer.hpp compiler/parser.cpp compiler/parser.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) compiler/main.cpp compiler/lexer.cpp compiler/parser.cpp $(LDFLAGS) -o $@

$(BUILD)/test_lexer: tests/test_lexer.cpp compiler/lexer.cpp compiler/lexer.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/test_lexer.cpp compiler/lexer.cpp $(LDFLAGS) -o $@

$(BUILD)/test_parser: tests/test_parser.cpp compiler/lexer.cpp compiler/lexer.hpp compiler/parser.cpp compiler/parser.hpp | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) tests/test_parser.cpp compiler/lexer.cpp compiler/parser.cpp $(LDFLAGS) -o $@

test: $(BUILD)/silvenc $(BUILD)/test_lexer $(BUILD)/test_parser
	$(BUILD)/test_lexer
	$(BUILD)/test_parser
	$(BUILD)/silvenc --parse examples/arithmetic.slvn
	$(BUILD)/silvenc --parse examples/control_flow.slvn
	$(BUILD)/silvenc --tokens examples/arithmetic.slvn > /dev/null
	$(BUILD)/silvenc --tokens examples/control_flow.slvn > /dev/null
	printf 'fn main()->i32 {\r\n  return 0b102;\n}\n' > $(BUILD)/invalid_lexer.slvn
	@rc=0; $(BUILD)/silvenc --tokens $(BUILD)/invalid_lexer.slvn > $(BUILD)/invalid_lexer.out 2> $(BUILD)/invalid_lexer.err || rc=$$?; \
	  test "$$rc" = 1 && test ! -s $(BUILD)/invalid_lexer.out && grep -F '2:10: E_LITERAL' $(BUILD)/invalid_lexer.err
	@rm -f $(BUILD)/invalid_lexer.slvn $(BUILD)/invalid_lexer.out $(BUILD)/invalid_lexer.err

clean:
	rm -f $(BUILD)/silvenc $(BUILD)/test_lexer $(BUILD)/test_parser
