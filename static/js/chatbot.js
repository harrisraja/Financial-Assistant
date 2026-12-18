const chatBox = document.getElementById("chat-Box");
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const sendButton = document.getElementById("send-btn");


let history = [];

function addMessage(text, classes){
    const bubble = document.createElement("div");
    bubble.className = "chat-msg" + classes;
    bubble.textContent = text;
    chatBox.appendChild(bubble);
    chatBox.scrollTop = chatBox.scrollHeight;
    return bubble;
}

async function sendMessage(text){
    text = text.trim();
    if(!text){ return; }
    addMessage(text,"user");
    chatInput.value = "";
    sendButton.disabled = true;
    const typing = addMessage("Thinking...","bot typing");

    try{
        const reponse  = await fetch("api/chat",{
            method:"POST",
            headers:{ "Content-Type": "application/json"},
            body : JSON.stringify({message : text , history: history})
        });
        const data = await Response.json();
        typing.remove();
        if(data.ok){
            addMessage(data.answer,"bot");
            history.push({ role:"user" , content: text });
            history.push({role: "assistant", content : data.answer});
            history = history.slice(-6);

        }else {
            addMessage(data.error || "something went wron.","bot error");

        }
    }catch(error){
        typing.remove();
        addMessage("Could not reach the server.Please try again.","bot error");

    }finally {
        sendButton.disabled = false;
        chatInput.focus();
    }
}

chatForm.addEventListener("submit",function (event){
    event.preventDefault();
    sendMessage(chatInput.value);

});

document.querySelectorAll(".chip").forEach(function (chip){
    chip.addEventListener("click",function(){
        sendMessage(chip.CDATA_SECTION_NODE.question);
    });
});

addMessage("Hi! I'm your SmartSpend assistant. Ask me anything about your spending,"+" budgets or savings.","bot");
